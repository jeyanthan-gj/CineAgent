"""Group available showtimes for the customer chat."""

from datetime import datetime
from zoneinfo import ZoneInfo


IST = ZoneInfo("Asia/Kolkata")


def show_start(show: dict) -> datetime:
    day = show["show_date"]
    clock = show["show_time"].strip().upper()
    for fmt in ("%I:%M %p", "%H:%M", "%H:%M:%S"):
        try:
            return datetime.strptime(f"{day} {clock}", f"%Y-%m-%d {fmt}").replace(tzinfo=IST)
        except ValueError:
            continue
    raise ValueError("Invalid show time")


def upcoming_shows(shows: list[dict]) -> list[dict]:
    now = datetime.now(IST)
    upcoming = []
    for show in shows:
        try:
            if show["status"] == "SCHEDULED" and (start := show_start(show)) > now:
                upcoming.append((start, show))
        except (KeyError, TypeError, ValueError):
            continue
    return [show for _, show in sorted(upcoming, key=lambda item: item[0])]
