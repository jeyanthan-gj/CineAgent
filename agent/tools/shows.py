from typing import Literal

from langchain_core.tools import tool

from .client import request


def list_shows(
    movie_id: int | None = None,
    theatre_id: int | None = None,
    show_date: str | None = None,
    format: Literal["2D", "3D", "IMAX", "4DX"] | None = None,
    language: str | None = None,
) -> list[dict]:
    """Find shows using optional filters. Dates use YYYY-MM-DD and showtimes use IST."""
    return request("GET", "/shows", params={
        "movie_id": movie_id,
        "theatre_id": theatre_id,
        "show_date": show_date,
        "format": format,
        "language": language,
    })


def get_show(show_id: int) -> dict:
    """Get a show by ID, including its time, format and status."""
    return request("GET", f"/shows/{show_id}")


@tool
def list_shows_tool(
    movie_id: int | None = None,
    theatre_id: int | None = None,
    show_date: str | None = None,
    format: Literal["2D", "3D", "IMAX", "4DX"] | None = None,
    language: str | None = None,
) -> list[dict]:
    """Find shows using optional filters. Dates use YYYY-MM-DD and showtimes use IST."""
    return list_shows(movie_id, theatre_id, show_date, format, language)


@tool
def get_show_tool(show_id: int) -> dict:
    """Get a show by ID, including its time, format and status."""
    return get_show(show_id)
