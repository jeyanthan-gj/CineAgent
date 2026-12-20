import json
from uuid import uuid4
from typing import Literal
from datetime import datetime
from zoneinfo import ZoneInfo

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, Field

from agents.booking import build_booking_graph
from agents.discovery import build_discovery_graph
from graph.state import AgentName, BookingState
from models.llm import llm
from tools.client import CineAgentError
from tools.seats import list_show_seats
from tools.shows import get_show
from utils.showtimes import upcoming_shows


class Route(BaseModel):
    destination: AgentName = Field(description="The agent that should handle the latest message.")
    display: Literal["movies", "showtimes", "chat"] = Field(
        default="chat", description="Use movies for catalogue browsing, showtimes for screening choices, and chat for other requests."
    )


router = llm.with_structured_output(Route)
supervisor_prompt = (
    "Route the latest message for a cinema ticket booking chatbot. Route catalogue, theatre, "
    "screen, showtime, seat availability and price questions to discovery. Route requests to "
    "hold or release seats, book, pay, check a booking or cancel to booking. Use the "
    "recent conversation to interpret short follow-ups. For greetings or unrelated messages "
    "choose supervisor. If the user requests a booking but has not identified a show or seats "
    "and those details aren't in the conversation, route to discovery. Requests to see "
    "the seat map or choose seats go to discovery for the selected show. After the map has "
    "been shown and the customer names seats they want to book, route to booking. "
    "For display, choose movies when asked what movies are playing or for a movie list, even "
    "if discovery needs to check schedules. Choose showtimes when asked for screening times, "
    "or when a movie has been picked and the customer needs to select a screening. "
    "Choose chat for seat maps, bookings, payments, greetings and other replies."
)


def supervise(state: BookingState) -> dict:
    if state.get("requested_show_id") is not None:
        return {"active_agent": "discovery", "display": "chat"}
    history = [
        message for message in state["messages"]
        if isinstance(message, HumanMessage) or (
            isinstance(message, AIMessage) and not message.tool_calls and message.content
        )
    ]
    now = datetime.now(ZoneInfo("Asia/Kolkata"))
    context = SystemMessage(content=(
        f"{supervisor_prompt}\nCurrent local time: {now.isoformat()}. "
        f"Previous agent: {state.get('active_agent', 'supervisor')}."
    ))
    route = router.invoke([context, *history[-12:]])
    return {"active_agent": route.destination, "display": route.display if route.destination == "discovery" else "chat"}


def route_to_agent(state: BookingState) -> str:
    if state.get("requested_show_id") is not None:
        return "selected_show"
    return state["active_agent"]


def load_selected_show(state: BookingState) -> dict:
    """Fetch the exact show selected from a button and keep its seats in chat memory."""
    show_id = state["requested_show_id"]
    update = {"requested_show_id": None}
    try:
        show = get_show(show_id)
        if not upcoming_shows([show]):
            return {**update, "messages": [AIMessage(content="That show is no longer available. Please pick another time.")]}
        seats = list_show_seats(show_id)
    except CineAgentError:
        return {**update, "messages": [AIMessage(content="I couldn’t load seats for that show. Try selecting it again.")]}
    if not seats:
        return {**update, "messages": [AIMessage(content="There’s no seat layout for that show yet. Please pick another time.")]}
    call_id = f"show-seats-{uuid4().hex}"
    available = any(seat["status"] == "AVAILABLE" for seat in seats)
    reply = (
        "Which seats would you like? You can say something like ‘Book E5 and E6.’"
        if available else "There are no seats available for this show right now. Want to try another time?"
    )
    return {**update, "messages": [
        AIMessage(content="", tool_calls=[{"name": "list_show_seats_tool", "args": {"show_id": show_id}, "id": call_id}]),
        ToolMessage(name="list_show_seats_tool", tool_call_id=call_id, content=json.dumps(seats)),
        AIMessage(content=reply),
    ]}


def answer_general(state: BookingState) -> dict:
    prompt = SystemMessage(content=(
        "You are a cinema booking assistant. Greet the customer or explain that you can "
        "help find films, showtimes and seats, and manage bookings. Do not invent movie, "
        "price or booking details. Keep replies brief."
    ))
    history = [
        message for message in state["messages"]
        if isinstance(message, HumanMessage) or (
            isinstance(message, AIMessage) and not message.tool_calls and message.content
        )
    ]
    return {"messages": [llm.invoke([prompt, *history[-12:]])]}


builder = StateGraph(BookingState)
builder.add_node("supervisor", supervise)
builder.add_node("discovery", build_discovery_graph())
builder.add_node("booking", build_booking_graph())
builder.add_node("general", answer_general)
builder.add_node("selected_show", load_selected_show)
builder.add_edge(START, "supervisor")
builder.add_conditional_edges("supervisor", route_to_agent, {
    "discovery": "discovery",
    "booking": "booking",
    "supervisor": "general",
    "selected_show": "selected_show",
})
builder.add_edge("discovery", END)
builder.add_edge("booking", END)
builder.add_edge("general", END)
builder.add_edge("selected_show", END)

graph = builder.compile(checkpointer=InMemorySaver())
