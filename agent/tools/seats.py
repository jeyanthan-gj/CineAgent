from langchain_core.tools import tool

from .client import request


def list_show_seats(show_id: int) -> list[dict]:
    """List all seats for one show, including their status and price."""
    return request("GET", f"/shows/{show_id}/seats")


def list_available_seats(show_id: int) -> list[dict]:
    """List available seats. Use each result's id for holds and bookings."""
    return request("GET", f"/shows/{show_id}/available-seats")


def hold_seats(show_id: int, seat_ids: list[int], user_id: str) -> list[dict]:
    """Hold show seats temporarily for a customer."""
    return request("POST", f"/shows/{show_id}/hold-seats",
                   body={"seat_ids": seat_ids, "user_id": user_id})


def release_seats(show_id: int, seat_ids: list[int], user_id: str) -> list[dict]:
    """Release standalone holds using the customer ID that created them."""
    return request("POST", f"/shows/{show_id}/release-seats",
                   body={"seat_ids": seat_ids, "user_id": user_id})


@tool
def list_show_seats_tool(show_id: int) -> list[dict]:
    """List all seats for one show, including their status and price."""
    return list_show_seats(show_id)


@tool
def list_available_seats_tool(show_id: int) -> list[dict]:
    """List available seats. Use each result's id for holds and bookings."""
    return list_available_seats(show_id)


@tool
def hold_seats_tool(show_id: int, seat_ids: list[int], user_id: str) -> list[dict]:
    """Hold show seats temporarily for a customer."""
    return hold_seats(show_id, seat_ids, user_id)


@tool
def release_seats_tool(show_id: int, seat_ids: list[int], user_id: str) -> list[dict]:
    """Release standalone holds using the customer ID that created them."""
    return release_seats(show_id, seat_ids, user_id)
