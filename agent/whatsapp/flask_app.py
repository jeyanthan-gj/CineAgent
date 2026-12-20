"""Flask webhook connecting Twilio WhatsApp to the CineAgent booking graph."""

import hashlib
import hmac
import json
import logging
import os
import re
import secrets
import time
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from io import BytesIO
from pathlib import Path
from threading import Lock
from urllib.parse import urlsplit

from dotenv import load_dotenv
from flask import Flask, Response, abort, request
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.types import Command
from PIL import Image, ImageDraw
from twilio.request_validator import RequestValidator
from twilio.rest import Client

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

from graph.workflow import graph
from tools.bookings import get_booking
from tools.movies import get_movie
from tools.screens import list_screens
from tools.shows import get_show
from tools.theatres import get_theatre
from utils.movie_ticket import render_movie_ticket
from utils.payment_qr import render_mock_payment_card
from utils.posters import fetch_poster, placeholder_poster
from utils.seat_layout import fitted_text, render_seat_layout
from utils.showtimes import show_start, upcoming_shows


logger = logging.getLogger(__name__)
flask_app = Flask(__name__)
WEBHOOK_PATH = "/whatsapp"
WEBHOOK_URL = os.environ.get("TWILIO_WEBHOOK_URL", "").strip()
PUBLIC_URL = urlsplit(WEBHOOK_URL)
BASE_URL = f"{PUBLIC_URL.scheme}://{PUBLIC_URL.netloc}"
ACCOUNT_SID = os.environ.get("TWILIO_ACCOUNT_SID", "").strip()
AUTH_TOKEN = os.environ.get("TWILIO_AUTH_TOKEN", "").strip()
SENDER = os.environ.get("TWILIO_WHATSAPP_NUMBER", "").strip()
if SENDER and not SENDER.startswith("whatsapp:"):
    SENDER = f"whatsapp:{SENDER}"

MEDIA_TTL = 3600
MEDIA_LIMIT = 128
MESSAGE_TTL = 86400
MESSAGE_LIMIT = 4096
state_lock = Lock()
workers = ThreadPoolExecutor(max_workers=4, thread_name_prefix="cineagent-whatsapp")
seen_messages: OrderedDict[str, float] = OrderedDict()
images: OrderedDict[str, tuple[float, bytes]] = OrderedDict()


@dataclass
class Conversation:
    lock: Lock = field(default_factory=Lock)
    choices: dict[int, tuple[int, str]] = field(default_factory=dict)
    pending: object = None


conversations: dict[str, Conversation] = {}


def settings_to_fix() -> list[str]:
    settings = {
        "TWILIO_ACCOUNT_SID": ACCOUNT_SID,
        "TWILIO_AUTH_TOKEN": AUTH_TOKEN,
        "TWILIO_WHATSAPP_NUMBER": re.fullmatch(r"whatsapp:\+\d{7,15}", SENDER),
        "TWILIO_WEBHOOK_URL": (
            PUBLIC_URL.scheme == "https" and PUBLIC_URL.hostname and PUBLIC_URL.path == WEBHOOK_PATH
            and not PUBLIC_URL.username and not PUBLIC_URL.password
            and not PUBLIC_URL.query and not PUBLIC_URL.fragment
        ),
    }
    return [name for name, value in settings.items() if not value]


@flask_app.get("/")
def health() -> dict:
    missing = settings_to_fix()
    return {"status": "configuration_required" if missing else "ready", "settings": missing}


def remember_message(sid: str) -> bool:
    with state_lock:
        now = time.monotonic()
        while seen_messages and next(iter(seen_messages.values())) <= now:
            seen_messages.popitem(last=False)
        if sid in seen_messages:
            return False
        if len(seen_messages) >= MESSAGE_LIMIT:
            seen_messages.popitem(last=False)
        seen_messages[sid] = now + MESSAGE_TTL
        return True


def publish_image(data: bytes) -> str:
    token = secrets.token_urlsafe(24)
    with state_lock:
        now = time.monotonic()
        while images and next(iter(images.values()))[0] <= now:
            images.popitem(last=False)
        if len(images) >= MEDIA_LIMIT:
            images.popitem(last=False)
        images[token] = (now + MEDIA_TTL, data)
    return f"{BASE_URL}/whatsapp/media/{token}.png"


@flask_app.get("/whatsapp/media/<token>.png")
def media(token: str) -> Response:
    with state_lock:
        entry = images.get(token)
        if entry is None or entry[0] <= time.monotonic():
            images.pop(token, None)
            abort(404)
        data = entry[1]
    return Response(
        b"" if request.method == "HEAD" else data,
        media_type="image/png",
        headers={"Content-Length": str(len(data)), "Cache-Control": "private, no-store"},
    )


def send(client: Client, recipient: str, text: str = "", image: bytes | None = None) -> None:
    if image is not None:
        client.messages.create(from_=SENDER, to=recipient, body=text or None,
                               media_url=[publish_image(image)])
        return
    while text:
        cut = len(text) if len(text) <= 1500 else text.rfind("\n", 0, 1500)
        if cut <= 0:
            cut = min(len(text), 1500)
        client.messages.create(from_=SENDER, to=recipient, body=text[:cut])
        text = text[cut:].lstrip()


def tool_results(messages: list, name: str) -> list:
    results = []
    for message in reversed(messages):
        if isinstance(message, HumanMessage):
            break
        if not isinstance(message, ToolMessage) or message.name != name or message.status == "error":
            continue
        try:
            data = json.loads(message.content)
        except (TypeError, ValueError):
            continue
        results.append(data)
    return list(reversed(results))


def show_results(messages: list) -> list[dict]:
    by_id = {}
    for batch in tool_results(messages, "list_shows_tool"):
        if isinstance(batch, list):
            by_id.update({show["id"]: show for show in batch})
    return upcoming_shows(list(by_id.values()))


def movie_results(messages: list) -> list[dict]:
    movies = {}
    for batch in tool_results(messages, "list_movies_tool"):
        if isinstance(batch, list):
            movies.update({record["id"]: record for record in batch})
    for movie in tool_results(messages, "get_movie_tool"):
        if isinstance(movie, dict):
            movies[movie["id"]] = movie
    show_batches = tool_results(messages, "list_shows_tool")
    if show_batches:
        movie_ids = dict.fromkeys(show["movie_id"] for show in show_results(messages))
        for identifier in movie_ids:
            if identifier not in movies:
                movies[identifier] = get_movie(identifier)
        movies = {identifier: movies[identifier] for identifier in movie_ids}
    return sorted(movies.values(), key=lambda movie: movie["title"].casefold())


def poster_pages(movies: list[dict]):
    """Render WhatsApp-friendly grids instead of requiring a native carousel template."""
    with ThreadPoolExecutor(max_workers=6) as pool:
        posters = list(pool.map(fetch_poster, (movie.get("poster_url") for movie in movies)))
    fallback = placeholder_poster()
    for start in range(0, len(movies), 6):
        batch = movies[start:start + 6]
        rows = (len(batch) + 2) // 3
        page = Image.new("RGB", (780, 36 + rows * 386), "#F4F6FA")
        draw = ImageDraw.Draw(page)
        for index, movie in enumerate(batch):
            x, y = 18 + (index % 3) * 254, 18 + (index // 3) * 386
            draw.rounded_rectangle((x, y, x + 234, y + 368), radius=14, fill="#FFFFFF")
            with Image.open(BytesIO(posters[start + index] or fallback)) as artwork:
                page.paste(artwork.convert("RGB").resize((208, 312), Image.Resampling.LANCZOS), (x + 13, y + 12))
            fitted_text(draw, (x + 117, y + 338), movie["title"], 214, 18, fill="#142238", bold=True)
            if movie.get("genres"):
                fitted_text(draw, (x + 117, y + 357), movie["genres"], 214, 13, fill="#506078")
        output = BytesIO()
        page.save(output, format="PNG")
        yield output.getvalue()


def showtime_text(shows: list[dict], conversation: Conversation) -> str:
    conversation.choices.clear()
    theatres, screens, movies, groups = {}, {}, {}, {}
    for show in shows[:30]:
        theatre_id, movie_id = show["theatre_id"], show["movie_id"]
        if theatre_id not in theatres:
            theatres[theatre_id] = get_theatre(theatre_id)["name"]
            screens.update({screen["id"]: screen["name"] for screen in list_screens(theatre_id)})
        if movie_id not in movies:
            movies[movie_id] = get_movie(movie_id)["title"]
        theatre, movie = theatres[theatre_id], movies[movie_id]
        start = show_start(show)
        time_label = start.strftime("%I:%M %p").lstrip("0")
        day = start.strftime("%a, %d %b")
        screen = screens.get(show["screen_id"], "Cinema screen")
        option = len(conversation.choices) + 1
        label = f"{movie} at {theatre}, {screen}, {day} at {time_label} ({show['format']}, {show['language']})"
        conversation.choices[option] = (show["id"], label)
        groups.setdefault((movie, day, theatre), []).append(
            f"{option}. {time_label} · {show['format']} · {screen} · from ₹{show['base_price']:g}"
        )
    lines = ["Upcoming showtimes (IST)"]
    for (movie, day, theatre), options in groups.items():
        lines.append(f"\n*{movie} · {day}*\n{theatre}")
        lines.extend(options)
    lines.append("\nReply with a show number to see its seats, or ask for another date.")
    return "\n".join(lines)


def seat_map(messages: list) -> bytes | None:
    for seats in reversed(tool_results(messages, "list_show_seats_tool")):
        if not isinstance(seats, list) or not seats:
            continue
        show = get_show(seats[0]["show_id"])
        if any(seat["show_id"] != show["id"] for seat in seats):
            continue
        screen = next((item["name"] for item in list_screens(show["theatre_id"])
                       if item["id"] == show["screen_id"]), "Cinema screen")
        return render_seat_layout(
            seats, movie_title=get_movie(show["movie_id"])["title"],
            theatre_name=get_theatre(show["theatre_id"])["name"], screen_name=screen,
            show_date=show["show_date"], show_time=show["show_time"],
        )
    return None


def deliver_ticket(client: Client, recipient: str, user_id: str, messages: list) -> None:
    for payment in reversed(tool_results(messages, "pay_booking_tool")):
        if not isinstance(payment, dict) or payment.get("status") != "SUCCESS":
            continue
        booking = get_booking(payment["booking_id"])
        if booking.get("status") != "CONFIRMED" or booking.get("user_id") != user_id:
            return
        poster = None
        try:
            show = get_show(booking["show_id"])
            poster = fetch_poster(get_movie(show["movie_id"]).get("poster_url"))
        except Exception:
            logger.info("Ticket poster unavailable")
        send(client, recipient, f"Your demo ticket for {booking['theatre_name']}.",
             render_movie_ticket(booking, poster=poster))
        return


def answer(client: Client, recipient: str, text: str, user_id: str, conversation: Conversation) -> None:
    config = {"configurable": {"thread_id": user_id}, "recursion_limit": 30}
    if conversation.pending is not None:
        pending = conversation.pending
        choice = text.casefold()
        if choice not in {"yes", "y", "no", "n"}:
            send(client, recipient, "Reply YES to approve or NO to decline.")
            return
        action = pending.value
        decision = {"approved": choice in {"yes", "y"}, "action": action["action"], "details": action["details"]}
        graph_input = Command(resume={pending.id: decision})
    else:
        graph_input = {"messages": [HumanMessage(content=text)], "user_id": user_id}
        if re.fullmatch(r"[1-9][0-9]?", text) and conversation.choices:
            selection = conversation.choices.get(int(text))
            if selection is None:
                send(client, recipient, "Please choose a number from the showtime list.")
                return
            show_id, label = selection
            graph_input.update(requested_show_id=show_id, messages=[HumanMessage(content=label)])
        if not text:
            send(client, recipient, "Send me the name of a movie or ask what’s playing.")
            return
        conversation.choices.clear()

    result = graph.invoke(graph_input, config)
    messages = result.get("messages", [])
    interrupts = result.get("__interrupt__", ())
    conversation.pending = interrupts[0] if interrupts else None

    if conversation.pending is not None:
        action = conversation.pending.value
        prompt = f"{action['question']}\nReply YES to approve or NO to decline."
        if action["action"] == "pay_booking_tool":
            quote = action["details"]
            send(client, recipient, f"{prompt}\nMock payment only. No money will be charged.",
                 render_mock_payment_card(quote["booking_reference"], quote["total"]))
        else:
            send(client, recipient, prompt)
        return

    if result.get("display") == "movies":
        movies = movie_results(messages)
        if movies:
            for image in poster_pages(movies):
                send(client, recipient, "CineAgent movie catalogue", image)
            send(client, recipient, "Which movie would you like to see?")
            return
    elif result.get("display") == "showtimes":
        shows = show_results(messages)
        if shows:
            send(client, recipient, showtime_text(shows, conversation))
            return

    layout = seat_map(messages)
    if layout is not None:
        send(client, recipient, "Seat map · Reply with seat labels, such as E5 and E6.", layout)
    if messages and isinstance(messages[-1], AIMessage) and messages[-1].text.strip():
        send(client, recipient, messages[-1].text)
    deliver_ticket(client, recipient, user_id, messages)


def process_message(sender: str, text: str) -> None:
    digest = hmac.new(AUTH_TOKEN.encode(), f"{ACCOUNT_SID}:{sender}:{SENDER}".encode(), hashlib.sha256).hexdigest()
    user_id = f"wa-{digest}"
    with state_lock:
        conversation = conversations.setdefault(user_id, Conversation())
    client = Client(ACCOUNT_SID, AUTH_TOKEN)
    with conversation.lock:
        try:
            answer(client, sender, text, user_id, conversation)
        except Exception as error:
            # Avoid logging WhatsApp addresses or media URLs from provider errors.
            logger.error("WhatsApp turn failed: %s", type(error).__name__)
            try:
                send(client, sender, "I couldn’t finish that request. If you were paying or booking, ask me to check its status before trying again.")
            except Exception as send_error:
                logger.error("WhatsApp fallback delivery failed: %s", type(send_error).__name__)


@flask_app.post(WEBHOOK_PATH)
def inbound() -> Response:
    if settings_to_fix():
        abort(503)
    params = request.form
    signature = request.headers.get("X-Twilio-Signature", "")
    if not RequestValidator(AUTH_TOKEN).validate(WEBHOOK_URL, params, signature):
        abort(403)
    sender, sid = params.get("From", ""), params.get("MessageSid", "")
    if (
        params.get("AccountSid") != ACCOUNT_SID or params.get("To") != SENDER
        or not re.fullmatch(r"whatsapp:\+\d{7,15}", sender)
        or not re.fullmatch(r"(?:SM|MM)[a-fA-F0-9]{32}", sid)
    ):
        abort(400)
    if remember_message(sid):
        workers.submit(process_message, sender, params.get("Body", "").strip())
    return Response("<Response/>", mimetype="application/xml")


if __name__ == "__main__":
    flask_app.run(host="127.0.0.1", port=5000)
