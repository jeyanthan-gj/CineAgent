"""Customer chat interface for CineAgent."""

import json
import logging
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from uuid import uuid4

import streamlit as st
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.errors import GraphRecursionError
from langgraph.types import Command

from graph.workflow import graph
from tools.bookings import get_booking
from tools.client import CineAgentError
from tools.movies import get_movie
from tools.screens import list_screens
from tools.shows import get_show
from tools.theatres import get_theatre
from utils.movie_ticket import render_movie_ticket
from utils.payment_qr import render_mock_payment_qr
from utils.posters import fetch_poster, placeholder_poster
from utils.seat_layout import render_seat_layout
from utils.showtimes import show_start, upcoming_shows


logger = logging.getLogger(__name__)

st.set_page_config(page_title="CineAgent", page_icon="🎟️", layout="centered")

st.markdown(
    """
    <style>
    .block-container { max-width: 760px; padding-top: 3.5rem; }
    [data-testid="stChatMessage"] { border-radius: 1rem; }
    [data-testid="stChatMessage"] p { line-height: 1.55; }
    </style>
    """,
    unsafe_allow_html=True,
)


def new_chat() -> None:
    st.session_state.thread_id = uuid4().hex
    st.session_state.conversation = [
        ("assistant", "Hi! What movie would you like to see?")
    ]
    st.session_state.pending_approval = None
    st.session_state.displayed_seat_maps = set()


def add_reply(text: str) -> None:
    st.session_state.conversation.append(("assistant", text))


def movie_cards(messages: list, reply: str, *, browsing: bool = False) -> tuple[str, list[dict]]:
    """Pair movie titles in the reply with artwork from the current turn's tools."""
    catalogue = {}
    for message in reversed(messages):
        if isinstance(message, HumanMessage):
            break
        if (
            not isinstance(message, ToolMessage) or message.status == "error"
            or message.name not in {"list_movies_tool", "get_movie_tool"}
        ):
            continue
        try:
            data = json.loads(message.content)
        except (TypeError, ValueError):
            continue
        for movie in data if isinstance(data, list) else [data]:
            if isinstance(movie, dict) and isinstance(movie.get("title"), str) and movie["title"].strip():
                catalogue.setdefault(movie["title"].casefold(), movie)

    matches = {}
    if catalogue:
        # Match longer titles first so a title contained in another is not shown twice.
        titles = "|".join(re.escape(key) for key in sorted(catalogue, key=len, reverse=True))
        for match in re.finditer(rf"(?<!\w)(?:{titles})(?!\w)", reply.casefold()):
            movie = catalogue[match.group().casefold()]
            matches.setdefault(movie["title"].casefold(), movie)
    if browsing and not matches:
        # A broad schedule lookup can supply the catalogue even without a movie tool result.
        shows = show_search_results(messages)
        movie_ids = list(dict.fromkeys(show["movie_id"] for show in upcoming_shows(shows)))
        if movie_ids:
            available = {movie.get("id"): movie for movie in catalogue.values()}
            for movie_id in movie_ids:
                try:
                    movie = available.get(movie_id) or get_movie(movie_id)
                except CineAgentError:
                    continue
                matches[movie["title"].casefold()] = movie
        elif not shows:
            matches = catalogue
    if not matches:
        return reply, []

    if len(matches) > 1:
        kept = []
        for line in reply.splitlines():
            bullet = re.fullmatch(r"\s*(?:[-*•]|\d+[.)])\s+(.+)", line)
            if bullet:
                title = re.fullmatch(r"\*\*(.+?)\*\*(?:\s*\([^()]*\))?", bullet.group(1).strip())
                if title and title.group(1).casefold() in matches:
                    continue
            kept.append(line)
        reply = "\n".join(kept).strip()
    with ThreadPoolExecutor(max_workers=6) as pool:
        images = list(pool.map(fetch_poster, (movie.get("poster_url") for movie in matches.values())))
    cards = [
        {"title": movie["title"], "genres": movie.get("genres"), "poster": image}
        for movie, image in zip(matches.values(), images)
    ]
    return reply, cards


def render_movie_cards(cards: list[dict]) -> None:
    fallback = placeholder_poster()
    for start in range(0, len(cards), 3):
        for column, movie in zip(st.columns(3), cards[start:start + 3]):
            with column:
                with st.container(border=True):
                    st.image(movie["poster"] or fallback, width="stretch")
                    st.text(movie["title"])
                    if movie["genres"]:
                        st.caption(movie["genres"])


def show_search_results(messages: list) -> list[dict]:
    """Collect the current turn's show search results."""
    options = {}
    for message in reversed(messages):
        if isinstance(message, HumanMessage):
            break
        if not isinstance(message, ToolMessage) or message.status == "error":
            continue
        if message.name in {"list_show_seats_tool", "list_available_seats_tool"}:
            return []
        if message.name != "list_shows_tool":
            continue
        try:
            results = json.loads(message.content)
        except (TypeError, ValueError):
            continue
        if isinstance(results, list):
            for show in results:
                if isinstance(show, dict) and "id" in show:
                    options.setdefault(show["id"], show)

    return list(options.values())


def showtime_cards(messages: list, *, requested: bool = False) -> list[dict]:
    upcoming = upcoming_shows(show_search_results(messages))
    if not requested and len({show["movie_id"] for show in upcoming}) != 1:
        return []
    dates = sorted({show["show_date"] for show in upcoming})[:3]
    upcoming = [show for show in upcoming if show["show_date"] in dates][:36]
    if not upcoming:
        return []
    try:
        with ThreadPoolExecutor(max_workers=6) as pool:
            movie_ids = list(dict.fromkeys(show["movie_id"] for show in upcoming))
            theatre_ids = list(dict.fromkeys(show["theatre_id"] for show in upcoming))
            movies = dict(zip(movie_ids, pool.map(get_movie, movie_ids)))
            theatres = dict(zip(theatre_ids, pool.map(get_theatre, theatre_ids)))
            screens = {
                screen["id"]: screen["name"]
                for layout in pool.map(list_screens, theatre_ids)
                for screen in layout
            }
        return [
            {
                "show_id": show["id"],
                "movie": movies[show["movie_id"]]["title"],
                "theatre": theatres[show["theatre_id"]]["name"],
                "area": theatres[show["theatre_id"]].get("area"),
                "screen": screens.get(show["screen_id"], "Cinema screen"),
                "day": show["show_date"],
                "time": show_start(show).strftime("%I:%M %p").lstrip("0"),
                "format": show["format"],
                "language": show["language"],
                "price": show["base_price"],
            }
            for show in upcoming
        ]
    except Exception:
        logger.exception("Could not build showtime cards")
        return []


def render_showtime_cards(cards: list[dict], message_index: int) -> None:
    groups = {}
    for show in cards:
        groups.setdefault((show["day"], show["movie"]), {}).setdefault(
            (show["theatre"], show["area"]), []
        ).append(show)
    button_index = 0
    for (day, movie), theatres in groups.items():
        label = date.fromisoformat(day).strftime("%a, %d %b")
        st.subheader(movie)
        st.caption(f"{label} · All times IST")
        for (theatre, area), shows in theatres.items():
            with st.container(border=True):
                st.text(f"{theatre} · {area}" if area else theatre)
                for start in range(0, len(shows), 3):
                    batch = shows[start:start + 3]
                    for column, show in zip(st.columns(len(batch)), batch):
                        label = f"{show['time']} · {show['format']} · from ₹{show['price']:g}"
                        with column:
                            clicked = st.button(
                                label,
                                key=f"showtime-{message_index}-{button_index}",
                                disabled=st.session_state.pending_approval is not None,
                                width="stretch",
                            )
                            st.caption(f"{show['screen']} · {show['language']}")
                        button_index += 1
                        if clicked:
                            choice = (
                                f"{show['movie']} at {theatre}, {show['screen']}, "
                                f"{date.fromisoformat(day):%d %b %Y} at {show['time']} "
                                f"({show['language']}, {show['format']})"
                            )
                            st.session_state.conversation.append(("user", choice))
                            respond({
                                "messages": [HumanMessage(content=choice)],
                                "user_id": f"web-{st.session_state.thread_id}",
                                "requested_show_id": show["show_id"],
                            })
                            st.rerun()


def add_seat_map(messages: list) -> None:
    """Add one seat map from this turn's latest successful full seat lookup."""
    displayed = st.session_state.displayed_seat_maps
    for message in reversed(messages):
        if isinstance(message, HumanMessage):
            return
        if not isinstance(message, ToolMessage) or message.name != "list_show_seats_tool":
            continue
        if message.status == "error" or message.tool_call_id in displayed:
            continue
        try:
            seats = json.loads(message.content)
            if not isinstance(seats, list) or not seats:
                continue
            show = get_show(seats[0]["show_id"])
            if any(seat["show_id"] != show["id"] for seat in seats):
                raise ValueError("Seat lookup contained multiple shows")
            movie = get_movie(show["movie_id"])
            theatre = get_theatre(show["theatre_id"])
            screens = list_screens(show["theatre_id"])
            screen_name = next(
                (screen["name"] for screen in screens if screen["id"] == show["screen_id"]),
                "Cinema screen",
            )
            image = render_seat_layout(
                seats,
                movie_title=movie["title"],
                theatre_name=theatre["name"],
                screen_name=screen_name,
                show_date=show["show_date"],
                show_time=show["show_time"],
            )
        except Exception:
            logger.exception("Could not create the seat map")
            add_reply("I couldn’t display the seat map. You can still ask me for available seat labels and prices.")
            return
        displayed.add(message.tool_call_id)
        st.session_state.conversation.append(("assistant", image))
        return


def add_paid_ticket(messages: list) -> None:
    """Issue one ticket on a fresh successful payment and verified confirmed booking."""
    for message in reversed(messages):
        if isinstance(message, HumanMessage):
            return
        if not isinstance(message, ToolMessage) or message.name != "pay_booking_tool" or message.status == "error":
            continue
        try:
            payment = json.loads(message.content)
            if not isinstance(payment, dict) or payment.get("status") != "SUCCESS":
                continue
            booking = get_booking(payment["booking_id"])
            if booking.get("status") != "CONFIRMED" or booking.get("user_id") != f"web-{st.session_state.thread_id}":
                return
            reference = booking["booking_reference"]
            if any(
                isinstance(content, dict) and content.get("ticket_reference") == reference
                for _, content in st.session_state.conversation
            ):
                return
            poster = None
            try:
                show = get_show(booking["show_id"])
                poster = fetch_poster(get_movie(show["movie_id"]).get("poster_url"))
            except (CineAgentError, KeyError):
                logger.info("Poster unavailable for confirmed ticket")
            st.session_state.conversation.append(("assistant", {
                "ticket": render_movie_ticket(booking, poster=poster), "ticket_reference": reference,
                "theatre": booking["theatre_name"],
            }))
        except Exception:
            logger.exception("Could not prepare the confirmed ticket")
            add_reply("I couldn’t prepare the ticket image. Your booking details are still available in the chat.")
        return


def respond(graph_input: dict | Command) -> None:
    config = {
        "configurable": {"thread_id": st.session_state.thread_id},
        "recursion_limit": 30,
    }
    try:
        with st.spinner("Working on it…"):
            result = graph.invoke(graph_input, config)
    except GraphRecursionError:
        add_reply("I couldn’t finish that search. Which day or theatre would you like me to try?")
        return
    except Exception:
        logger.exception("The booking graph failed")
        add_reply(
            "Something went wrong. If you were booking or paying, ask me to check "
            "the status before trying again."
        )
        return

    messages = result.get("messages", [])
    add_seat_map(messages)
    interrupts = result.get("__interrupt__", ())
    if interrupts:
        pending = interrupts[0]
        st.session_state.pending_approval = pending
        add_reply(pending.value["question"])
        return

    if messages and isinstance(messages[-1], AIMessage) and messages[-1].text.strip():
        display = result.get("display")
        if display == "showtimes" or display is None:
            showtimes = showtime_cards(messages, requested=display == "showtimes")
            if showtimes:
                st.session_state.conversation.append(("assistant", {"showtimes": showtimes}))
                return
        reply, cards = movie_cards(messages, messages[-1].text, browsing=display == "movies")
        if cards:
            st.session_state.conversation.append(("assistant", {"reply": reply, "movie_cards": cards}))
        elif reply:
            add_reply(reply)

    add_paid_ticket(messages)


if "thread_id" not in st.session_state:
    new_chat()
elif "displayed_seat_maps" not in st.session_state:
    st.session_state.displayed_seat_maps = set()

heading, controls = st.columns([4, 1], vertical_alignment="center")
with heading:
    st.title("CineAgent")
    st.caption("Find a movie, pick a showtime, and book your seats.")
with controls:
    st.button(
        "New chat",
        on_click=new_chat,
        disabled=st.session_state.pending_approval is not None,
    )

for message_index, (role, text) in enumerate(st.session_state.conversation):
    with st.chat_message(role):
        if isinstance(text, bytes):
            st.image(text, caption="Seat map · Reply with seat labels, such as E5 and E6.")
        elif isinstance(text, dict):
            if "ticket" in text:
                st.image(text["ticket"], caption=f"Demo movie ticket · {text['theatre']}", width=440)
                reference = re.sub(r"[^a-zA-Z0-9_-]", "", text["ticket_reference"])
                st.download_button(
                    "Download ticket PNG", data=text["ticket"],
                    file_name=f"CineAgent-{reference}.png", mime="image/png",
                    key=f"ticket-{message_index}", on_click="ignore",
                )
            elif "showtimes" in text:
                render_showtime_cards(text["showtimes"], message_index)
                st.caption("Pick a time to see seats, or ask for another date.")
            else:
                render_movie_cards(text["movie_cards"])
                if text["reply"]:
                    st.markdown(text["reply"])
        else:
            st.markdown(text)

pending = st.session_state.pending_approval
if pending is not None:
    action = pending.value
    is_payment = action["action"] == "pay_booking_tool"
    if is_payment:
        quote = action["details"]
        with st.container(border=True):
            st.markdown("**Mock payment**")
            st.image(
                render_mock_payment_qr(quote["booking_reference"], quote["total"]),
                width=220,
                caption="Scan to view the demo payment details.",
            )
            st.caption("No money will be charged.")
    approve, decline = st.columns(2)
    label = "Simulate payment" if is_payment else "Approve"
    approved = approve.button(label, type="primary", width="stretch")
    declined = decline.button("Decline", width="stretch")
    if approved or declined:
        st.session_state.pending_approval = None
        st.session_state.conversation.append(("user", "Yes" if approved else "No"))
        decision = {
            "approved": approved,
            "action": action["action"],
            "details": action["details"],
        }
        respond(Command(resume={pending.id: decision}))
        st.rerun()

if message := st.chat_input("Ask about movies, shows, or seats…", disabled=pending is not None):
    if text := message.strip():
        st.session_state.conversation.append(("user", text))
        respond({
            "messages": [HumanMessage(content=text)],
            "user_id": f"web-{st.session_state.thread_id}",
        })
        st.rerun()
