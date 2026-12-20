"""Telegram polling adapter for the CineAgent booking workflow."""

import json
import logging
import os
import re
import secrets
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from io import BytesIO
from pathlib import Path

import httpx
from dotenv import load_dotenv
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.types import Command
from PIL import Image, ImageDraw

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


@dataclass
class Conversation:
    choices: dict[int, tuple[int, str]] = field(default_factory=dict)
    pending: object = None
    showtime_menu: str | None = None


class TelegramError(RuntimeError):
    def __init__(self, code: int, retry_after: int = 0):
        super().__init__(f"Telegram API returned code {code}")
        self.code = code
        self.retry_after = retry_after


class TelegramClient:
    def __init__(self, token: str, client: httpx.Client):
        self.base_url = f"https://api.telegram.org/bot{token}"
        self.client = client

    def call(self, method: str, params: dict, *, file=None):
        try:
            if file:
                key, name, content = file
                response = self.client.post(
                    f"{self.base_url}/{method}", data=params,
                    files={key: (name, content, "image/png")},
                )
            else:
                response = self.client.post(f"{self.base_url}/{method}", json=params)
            body = response.json()
        except (httpx.RequestError, ValueError):
            # Provider request URLs contain the bot token. Keep them out of exceptions.
            raise TelegramError(0) from None
        if not response.is_success or not body.get("ok"):
            raise TelegramError(
                body.get("error_code", response.status_code),
                body.get("parameters", {}).get("retry_after", 0),
            )
        return body["result"]


def send(client: TelegramClient, recipient: int, text: str = "", image: bytes | None = None,
         *, filename: str | None = None) -> None:
    if image is not None:
        client.call("sendPhoto", {"chat_id": recipient, "caption": text[:900]},
                    file=("photo", filename or "cineagent.png", image))
        if len(text) > 900:
            send(client, recipient, text[900:])
        return
    while text:
        cut = len(text) if len(text) <= 3500 else text.rfind("\n", 0, 3500)
        if cut <= 0:
            cut = min(len(text), 3500)
        client.call("sendMessage", {"chat_id": recipient, "text": text[:cut]})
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


def send_showtime_buttons(client: TelegramClient, recipient: int, shows: list[dict],
                          conversation: Conversation) -> None:
    conversation.choices.clear()
    menu = secrets.token_hex(8)
    conversation.showtime_menu = menu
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
        groups.setdefault((movie, day, theatre), []).append([{
            "text": f"{time_label} · {show['format']} · from ₹{show['base_price']:g} · {screen}",
            "callback_data": f"show:{menu}:{option}",
        }])
    send(client, recipient, "Upcoming showtimes (IST). Tap a time to see seats.")
    for (movie, day, theatre), buttons in groups.items():
        client.call("sendMessage", {
            "chat_id": recipient, "text": f"{movie} · {day}\n{theatre}",
            "reply_markup": {"inline_keyboard": buttons},
        })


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


def deliver_ticket(client: TelegramClient, recipient: int, user_id: str, messages: list) -> None:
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
             render_movie_ticket(booking, poster=poster), filename="cineagent-ticket.png")
        return


def answer(client: TelegramClient, recipient: int, text: str, user_id: str, conversation: Conversation) -> None:
    config = {"configurable": {"thread_id": user_id}, "recursion_limit": 30}
    if text == "/start":
        if conversation.pending is not None:
            send(client, recipient, "There’s a pending action. Reply YES to approve or NO to decline.")
        else:
            send(client, recipient, "Hi! What movie would you like to see?")
        return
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
        conversation.showtime_menu = None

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
                 render_mock_payment_card(quote["booking_reference"], quote["total"]), filename="mock-payment.png")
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
            send_showtime_buttons(client, recipient, shows, conversation)
            return

    layout = seat_map(messages)
    if layout is not None:
        send(client, recipient, "Seat map · Reply with seat labels, such as E5 and E6.", layout)
    if messages and isinstance(messages[-1], AIMessage) and messages[-1].text.strip():
        send(client, recipient, messages[-1].text)
    deliver_ticket(client, recipient, user_id, messages)


def handle_showtime_tap(client: TelegramClient, callback: dict, chat_id: int,
                        user_id: str, conversation: Conversation) -> None:
    data = callback.get("data") or ""
    match = re.fullmatch(r"show:([0-9a-f]{16}):([1-9][0-9]?)", data)
    if (callback.get("from", {}).get("id") != chat_id or not match
            or conversation.showtime_menu != match[1]
            or int(match[2]) not in conversation.choices):
        client.call("answerCallbackQuery", {
            "callback_query_id": callback["id"], "text": "This show list has expired. Ask for showtimes again.",
        })
        return
    if conversation.pending is not None:
        client.call("answerCallbackQuery", {
            "callback_query_id": callback["id"], "text": "Approve or decline your pending action first.",
        })
        return
    client.call("answerCallbackQuery", {"callback_query_id": callback["id"], "text": "Loading seats…"})
    answer(client, chat_id, match[2], user_id, conversation)


def poll(client: TelegramClient, allowed_chat_ids: set[int]) -> None:
    conversations: dict[int, Conversation] = {}
    offset = None
    bot = client.call("getMe", {})
    bot_id = bot["id"]
    print(f"Listening for Telegram messages as @{bot['username']}. Press Ctrl+C to exit.")
    while True:
        request = {"timeout": 25, "allowed_updates": ["message", "callback_query"]}
        if offset is not None:
            request["offset"] = offset
        try:
            updates = client.call("getUpdates", request)
        except TelegramError as error:
            if error.code in {401, 403, 404, 409}:
                raise
            logger.warning("Telegram polling interrupted (code %s). Retrying.", error.code)
            time.sleep(max(3, error.retry_after))
            continue

        for update in updates:
            offset = update["update_id"] + 1
            callback = update.get("callback_query")
            message = callback.get("message", {}) if callback else update.get("message", {})
            chat = message.get("chat", {})
            chat_id = chat.get("id")
            if chat.get("type") != "private" or chat_id is None:
                continue
            if allowed_chat_ids and chat_id not in allowed_chat_ids:
                continue
            text = message.get("text", "").strip()
            if text.startswith("/start "):
                text = "/start"
            conversation = conversations.setdefault(chat_id, Conversation())
            try:
                user_id = f"tg-{bot_id}-{chat_id}"
                if callback:
                    handle_showtime_tap(client, callback, chat_id, user_id, conversation)
                else:
                    answer(client, chat_id, text, user_id, conversation)
            except Exception as error:
                logger.warning("Telegram turn failed (%s).", type(error).__name__)
                try:
                    send(client, chat_id, "I couldn’t finish that request. If you were booking or paying, ask me to check the status before trying again.")
                except TelegramError:
                    logger.warning("Telegram could not deliver the fallback message.")


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    if not re.fullmatch(r"[0-9]+:[A-Za-z0-9_-]+", token):
        raise SystemExit("Set TELEGRAM_BOT_TOKEN in the project .env using the token from BotFather.")
    try:
        allowed = {int(value) for value in os.getenv("TELEGRAM_ALLOWED_CHAT_IDS", "").split(",") if value.strip()}
    except ValueError:
        raise SystemExit("TELEGRAM_ALLOWED_CHAT_IDS must contain comma-separated numeric chat IDs.") from None
    try:
        with httpx.Client(timeout=httpx.Timeout(40.0, connect=8.0)) as http:
            poll(TelegramClient(token, http), allowed)
    except TelegramError as error:
        if error.code == 409:
            raise SystemExit("Telegram polling is already running elsewhere or this bot still has a webhook configured.") from None
        raise SystemExit(str(error)) from None
    except KeyboardInterrupt:
        print("\nTelegram bot stopped.")


if __name__ == "__main__":
    main()
