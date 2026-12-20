import json
from datetime import UTC, datetime, timedelta
from threading import Lock

from langchain_core.messages import SystemMessage, ToolMessage
from langgraph.graph import START, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition
from langgraph.types import interrupt

from graph.state import BookingState
from models.llm import llm
from tools.bookings import cancel_booking_tool, create_booking_tool, get_booking, get_booking_tool
from tools.client import CineAgentError
from tools.payments import pay_booking_tool
from tools.movies import get_movie
from tools.seats import hold_seats_tool, list_show_seats, release_seats_tool
from tools.shows import get_show
from tools.theatres import get_theatre


BOOKING_TOOLS = [
    hold_seats_tool, release_seats_tool, create_booking_tool, get_booking_tool,
    cancel_booking_tool, pay_booking_tool,
]
MUTATIONS = {tool.name for tool in BOOKING_TOOLS} - {"get_booking_tool"}
BOOKING_BY_ID = {"get_booking_tool", "cancel_booking_tool", "pay_booking_tool"}

model = llm.bind_tools(BOOKING_TOOLS)
prompt = SystemMessage(content=(
    "Manage the customer's mock cinema booking using the available tools. Use the "
    "show-seat IDs from discovery results. Ask for missing details instead of guessing. "
    "Call at most one tool at a time. Use the trusted customer ID provided in the system "
    "message. The terminal asks for confirmation before changing any booking or seat. "
    "If the customer declines, acknowledge that and wait for new instructions. "
    "Successful mock payment confirms a pending booking. If a hold or booking expired, "
    "ask the customer to check availability again. Never claim success after a tool error "
    "and never retry a write after a connection failure. Talk like a friendly cinema clerk. "
    "Never reveal or request database IDs, tool names, JSON or internal status codes. "
    "Use the discovery and booking results in memory to resolve the customer's words to IDs. "
    "Show movie titles, theatre names, showtimes, seat labels, totals and public booking references. "
    "Use the default mock payment method unless the customer names one. "
    "Say 'mock payment' so customers know no real charge occurs. Keep replies concise."
))

# Cache completed call results for this process. The backend has no durable idempotency key.
receipts: dict[tuple[str, str], ToolMessage] = {}
receipt_lock = Lock()


def respond(state: BookingState) -> dict:
    customer = SystemMessage(content=f"Trusted customer ID is {state['user_id']}.")
    return {"messages": [model.invoke([prompt, customer, *state["messages"]])]}


def error_message(call: dict, detail: str) -> ToolMessage:
    return ToolMessage(content=detail, name=call["name"], tool_call_id=call["id"], status="error")


def owned_booking(args: dict, user_id: str) -> dict:
    booking_id = args.get("booking_id")
    if type(booking_id) is not int or booking_id < 1:
        raise ValueError("A valid booking ID is required.")
    booking = get_booking(booking_id)
    if booking["user_id"] != user_id:
        raise ValueError("This booking is unavailable for this customer.")
    return booking


def payment_total(booking: dict) -> float:
    if booking["status"] != "PENDING":
        raise ValueError(f"Payment requires a pending booking. Current status is {booking['status']}.")
    created = datetime.fromisoformat(booking["created_at"])
    if created.tzinfo is None:
        created = created.replace(tzinfo=UTC)
    if datetime.now(UTC) >= created + timedelta(minutes=10):
        raise ValueError("The booking hold has expired. Check seat availability again.")
    total = booking["total"]
    if not isinstance(total, (int, float)) or not 0 < total < float("inf"):
        raise ValueError("The booking has an invalid total.")
    return total


def approval_question(name: str, args: dict, user_id: str) -> str:
    if name in BOOKING_BY_ID:
        booking = owned_booking(args, user_id)
        args["booking_reference"] = booking["booking_reference"]
        description = f"{booking['movie_title']} at {booking['theatre_name']}"
        labels = ", ".join(booking["seat_codes"])
        if name == "pay_booking_tool":
            args["total"] = payment_total(booking)
            args.setdefault("payment_method", "MOCK")
            method = {"MOCK": "", "UPI": " via UPI", "CARD": " by card",
                      "NET_BANKING": " via net banking"}[args["payment_method"]]
            return (
                f"Make a mock payment of ₹{args['total']:,.2f}{method} for {description}, "
                f"seat(s) {labels}?"
            )
        return f"Cancel your booking for {description}, seat(s) {labels} ({booking['booking_reference']})?"

    show_id = args.get("show_id")
    seat_ids = args.get("seat_ids")
    if type(show_id) is not int or not isinstance(seat_ids, list) or not seat_ids or any(
        type(seat_id) is not int for seat_id in seat_ids
    ) or len(set(seat_ids)) != len(seat_ids):
        raise ValueError("Choose valid seats for one show before continuing.")
    show = get_show(show_id)
    seats = {seat["id"]: seat for seat in list_show_seats(show_id)}
    if any(seat_id not in seats for seat_id in seat_ids):
        raise ValueError("Some selected seats are unavailable for that show. Check availability again.")
    labels = ", ".join(seats[seat_id]["seat_code"] for seat_id in seat_ids)
    movie = get_movie(show["movie_id"])["title"]
    theatre = get_theatre(show["theatre_id"])["name"]
    date = datetime.fromisoformat(show["show_date"]).strftime("%d %b %Y")
    action = {
        "hold_seats_tool": "Hold",
        "release_seats_tool": "Release",
        "create_booking_tool": "Book",
    }[name]
    return f"{action} seat(s) {labels} for {movie} at {theatre} on {date} at {show['show_time']}?"


def approval(state: BookingState) -> dict:
    calls = state["messages"][-1].tool_calls
    if len(calls) != 1:
        return {"messages": [error_message(call, "Call one booking tool at a time.") for call in calls]}
    call = calls[0]
    name = call["name"]
    if name not in MUTATIONS:
        return {}
    args = {key: value for key, value in call["args"].items() if key != "user_id"}
    try:
        question = approval_question(name, args, state["user_id"])
    except (CineAgentError, KeyError, ValueError) as error:
        detail = "I couldn’t retrieve those booking details. Please check the show or booking again."
        return {"messages": [error_message(call, detail if isinstance(error, (CineAgentError, KeyError)) else str(error))]}
    decision = interrupt({"action": name, "details": args, "question": question})
    if decision != {"approved": True, "action": name, "details": args}:
        return {"messages": [error_message(call, "Customer declined. No action was taken.")]}

    # Record the approved quote on the tool call's graph state for the execution guard.
    return {"approved_call_id": call["id"], "approved_total": args.get("total")}


def after_approval(state: BookingState) -> str:
    return "respond" if isinstance(state["messages"][-1], ToolMessage) else "tools"


def guard_tool(request, execute):
    call = request.tool_call
    name = call["name"]
    user_id = request.state["user_id"]
    args = dict(call["args"])
    if "user_id" in args or name in {"hold_seats_tool", "release_seats_tool", "create_booking_tool"}:
        args.pop("user_id", None)
        if name in {"hold_seats_tool", "release_seats_tool", "create_booking_tool"}:
            args["user_id"] = user_id

    def run():
        try:
            if name in BOOKING_BY_ID:
                booking = owned_booking(args, user_id)
                if name == "pay_booking_tool":
                    if payment_total(booking) != request.state.get("approved_total"):
                        raise ValueError("The total changed. Ask the customer to approve the new total.")
            return execute(request.override(tool_call={**call, "args": args}))
        except (CineAgentError, ValueError) as error:
            if isinstance(error, CineAgentError) and error.status_code is None and name in MUTATIONS:
                return error_message(call, "Result unknown after a connection error. Check booking or seat status before proceeding.")
            return error_message(call, str(error))

    if name not in MUTATIONS:
        return run()
    if request.state.get("approved_call_id") != call["id"]:
        return error_message(call, "Customer approval is required.")
    key = (user_id, call["id"])
    with receipt_lock:
        if key not in receipts:
            receipts[key] = run()
        return receipts[key]


def update_booking_state(state: BookingState) -> dict:
    message = state["messages"][-1]
    if not isinstance(message, ToolMessage) or message.status == "error":
        return {}
    try:
        result = json.loads(message.content) if isinstance(message.content, str) else None
    except ValueError:
        return {}
    if not isinstance(result, dict):
        return {}
    if message.name == "pay_booking_tool" and result.get("status") == "SUCCESS":
        return {"booking_id": result["booking_id"], "booking_status": "CONFIRMED", "payment_status": "SUCCESS"}
    if message.name in {"create_booking_tool", "get_booking_tool", "cancel_booking_tool"}:
        update = {"booking_id": result["id"], "booking_status": result["status"]}
        if message.name == "create_booking_tool" or result["id"] != state.get("booking_id"):
            update["payment_status"] = None
        elif result["status"] == "CANCELLED" and state.get("payment_status") == "SUCCESS":
            update["payment_status"] = "REFUNDED"
        return update
    return {}


def build_booking_graph():
    builder = StateGraph(BookingState)
    builder.add_node("respond", respond)
    builder.add_node("approval", approval)
    builder.add_node("tools", ToolNode(BOOKING_TOOLS, handle_tool_errors=True, wrap_tool_call=guard_tool))
    builder.add_node("update_booking_state", update_booking_state)
    builder.add_edge(START, "respond")
    builder.add_conditional_edges("respond", tools_condition, {"tools": "approval", "__end__": "__end__"})
    builder.add_conditional_edges("approval", after_approval, {"respond": "respond", "tools": "tools"})
    builder.add_edge("tools", "update_booking_state")
    builder.add_edge("update_booking_state", "respond")
    return builder.compile()
