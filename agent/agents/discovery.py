from datetime import datetime
from zoneinfo import ZoneInfo

from langchain_core.messages import SystemMessage
from langgraph.graph import START, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition

from graph.state import BookingState
from models.llm import llm
from tools.movies import get_movie_tool, list_movies_tool
from tools.screens import get_screen_seats_tool, list_screens_tool
from tools.seats import list_available_seats_tool, list_show_seats_tool
from tools.shows import get_show_tool, list_shows_tool
from tools.theatres import get_theatre_tool, list_theatres_tool


DISCOVERY_TOOLS = [
    list_movies_tool, get_movie_tool, list_theatres_tool, get_theatre_tool,
    list_screens_tool, get_screen_seats_tool, list_shows_tool, get_show_tool,
    list_show_seats_tool, list_available_seats_tool,
]

model = llm.bind_tools(DISCOVERY_TOOLS)
prompt = SystemMessage(content=(
    "Talk like a friendly cinema clerk. Use tool results for factual claims. "
    "In customer replies use movie titles, theatre names and areas, dates and times, "
    "screen names, formats, seat labels and prices. Keep all database IDs, tool names, "
    "raw JSON, poster URLs and status codes private. Never ask the customer for an ID. Resolve names, "
    "times and seat labels using tool results. Those results remain in conversation memory "
    "for the booking agent, so do not repeat IDs in prose. "
    "Offer upcoming scheduled shows in Indian Standard Time. Leave out past showtimes. "
    "If the customer has not picked a date, offer a few useful options or ask which day "
    "they prefer. List a few sensible seat choices with prices unless they ask for the full "
    "layout. When the customer wants to book or see a seat map and has picked a "
    "specific show, call list_show_seats_tool for that show before replying. The chat can "
    "then display the complete layout. Ask which seat labels they want. If multiple shows "
    "match, clarify the theatre and time before fetching seats. Keep replies short."
))


def respond(state: BookingState) -> dict:
    local_time = datetime.now(ZoneInfo("Asia/Kolkata"))
    clock = SystemMessage(content=f"Current local time in India is {local_time.isoformat()}.")
    return {"messages": [model.invoke([prompt, clock, *state["messages"]])]}


def build_discovery_graph():
    builder = StateGraph(BookingState)
    builder.add_node("respond", respond)
    builder.add_node("tools", ToolNode(DISCOVERY_TOOLS, handle_tool_errors=True))
    builder.add_edge(START, "respond")
    builder.add_conditional_edges("respond", tools_condition)
    builder.add_edge("tools", "respond")
    return builder.compile()
