from langchain_core.tools import tool

from .client import request


def list_screens(theatre_id: int | None = None) -> list[dict]:
    """List screens, optionally filtered by theatre ID."""
    return request("GET", "/screens", params={"theatre_id": theatre_id})


def get_screen_seats(screen_id: int) -> list[dict]:
    """Get the physical seating layout for a screen."""
    return request("GET", f"/screens/{screen_id}/seats")


@tool
def list_screens_tool(theatre_id: int | None = None) -> list[dict]:
    """List screens, optionally filtered by theatre ID."""
    return list_screens(theatre_id)


@tool
def get_screen_seats_tool(screen_id: int) -> list[dict]:
    """Get the physical seating layout for a screen."""
    return get_screen_seats(screen_id)
