from langchain_core.tools import tool

from .client import request


def create_booking(show_id: int, seat_ids: list[int], user_id: str) -> dict:
    """Create a pending booking using show-seat IDs and the customer's ID."""
    return request("POST", "/bookings",
                   body={"show_id": show_id, "seat_ids": seat_ids, "user_id": user_id})


def get_booking(booking_id: int) -> dict:
    """Get the customer's booking details and status by booking ID."""
    return request("GET", f"/bookings/{booking_id}")


def confirm_booking(booking_id: int) -> dict:
    """Manually confirm a pending booking as an alternative to mock payment."""
    return request("POST", f"/bookings/{booking_id}/confirm")


def cancel_booking(booking_id: int) -> dict:
    """Cancel a booking, release its seats and refund successful mock payments."""
    return request("POST", f"/bookings/{booking_id}/cancel")


@tool
def create_booking_tool(show_id: int, seat_ids: list[int], user_id: str) -> dict:
    """Create a pending booking using show-seat IDs and the customer's ID."""
    return create_booking(show_id, seat_ids, user_id)


@tool
def get_booking_tool(booking_id: int) -> dict:
    """Get the customer's booking details and status by booking ID."""
    return get_booking(booking_id)


@tool
def confirm_booking_tool(booking_id: int) -> dict:
    """Manually confirm a pending booking as an alternative to mock payment."""
    return confirm_booking(booking_id)


@tool
def cancel_booking_tool(booking_id: int) -> dict:
    """Cancel a booking, release its seats and refund successful mock payments."""
    return cancel_booking(booking_id)
