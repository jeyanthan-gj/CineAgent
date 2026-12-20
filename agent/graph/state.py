from typing import Literal

from langgraph.graph import MessagesState


AgentName = Literal["supervisor", "discovery", "booking"]


class BookingState(MessagesState, total=False):
    user_id: str
    active_agent: AgentName
    booking_id: int
    booking_status: str
    payment_status: str | None
    approved_call_id: str
    approved_total: float | None
    requested_show_id: int | None
    display: Literal["movies", "showtimes", "chat"]
