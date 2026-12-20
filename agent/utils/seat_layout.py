"""Render the latest show-seat data as a customer-facing PNG."""

from collections import defaultdict
from datetime import date
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


STYLES = {
    "AVAILABLE": ("#E2F4E9", "#146347"),
    "HELD": ("#FFEDCC", "#804404"),
    "BOOKED": ("#E5E9EF", "#4B586D"),
    "SELECTED": ("#DFE9FF", "#214792"),
    "UNKNOWN": ("#E8E4EC", "#584B63"),
}


def font(size: int, *, bold: bool = False):
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    try:
        return ImageFont.truetype(name, size)
    except OSError:
        return ImageFont.load_default(size=size)


def fitted_text(draw, position, text, limit, size, *, fill, bold=False):
    face = font(size, bold=bold)
    while size > 11 and draw.textlength(text, font=face) > limit:
        size -= 1
        face = font(size, bold=bold)
    if draw.textlength(text, font=face) > limit:
        while draw.textlength(text + "…", font=face) > limit:
            text = text[:-1]
        text += "…"
    draw.text(position, text, font=face, fill=fill, anchor="mm")


def render_seat_layout(
    seats: list[dict],
    *,
    movie_title: str,
    theatre_name: str,
    screen_name: str,
    show_date: str,
    show_time: str,
    selected_seat_codes: set[str] | None = None,
) -> bytes:
    """Draw actual row labels, seat labels, status and price without internal IDs."""
    if not seats:
        raise ValueError("There are no seats to display for this show.")

    rows = defaultdict(list)
    for seat in seats:
        rows[seat["row_label"]].append(seat)
    row_labels = sorted(rows, key=lambda label: (len(label), label))
    # Keep missing seats blank across rows and avoid empty columns absent from all rows.
    numbers = sorted({seat["seat_number"] for seat in seats})
    columns = {number: index for index, number in enumerate(numbers)}
    tile, gap, aisle = 62, 8, 28 if len(numbers) >= 6 else 0
    grid_width = len(numbers) * (tile + gap) - gap + aisle
    width = max(560, grid_width + 110)
    height = 290 + len(rows) * 65
    image = Image.new("RGB", (width, height), "#F5F7FB")
    draw = ImageDraw.Draw(image)
    dark, quiet = "#142238", "#506078"
    center = width // 2
    fitted_text(draw, (center, 37), movie_title, width - 64, 34, fill=dark, bold=True)
    fitted_text(draw, (center, 77), f"{theatre_name} · {screen_name}", width - 64, 20, fill=quiet)
    day = date.fromisoformat(show_date).strftime("%d %b %Y")
    fitted_text(draw, (center, 108), f"{day} · {show_time} IST", width - 64, 18, fill=quiet)
    draw.rounded_rectangle((center - 160, 135, center + 160, 164), radius=11, fill="#DCE5F2")
    draw.text((center, 149), "SCREEN", fill=dark, font=font(14, bold=True), anchor="mm")

    left = (width - grid_width) // 2
    selected = selected_seat_codes or set()
    shown_statuses = set()
    available = 0
    for row_index, label in enumerate(row_labels):
        y = 188 + row_index * 65
        fitted_text(draw, (left - 24, y + 25), label, 42, 16, fill=quiet, bold=True)
        for seat in rows[label]:
            index = columns[seat["seat_number"]]
            x = left + index * (tile + gap)
            if index >= len(numbers) // 2:
                x += aisle
            status = seat["status"]
            available += status == "AVAILABLE"
            if status == "AVAILABLE" and seat["seat_code"] in selected:
                status = "SELECTED"
            status = status if status in STYLES else "UNKNOWN"
            shown_statuses.add(status)
            fill, ink = STYLES[status]
            draw.rounded_rectangle((x, y, x + tile - 1, y + 51), radius=10, fill=fill, outline=ink, width=2)
            fitted_text(draw, (x + tile // 2, y + 15), seat["seat_code"], tile - 8, 16, fill=ink, bold=True)
            price = f"{seat['price']:,.2f}".rstrip("0").rstrip(".")
            fitted_text(draw, (x + tile // 2, y + 36), f"₹{price}", tile - 8, 13, fill=ink)

    legend = [("AVAILABLE", "Available"), ("HELD", "Held"), ("BOOKED", "Booked")]
    if "SELECTED" in shown_statuses:
        legend.append(("SELECTED", "Selected"))
    if "UNKNOWN" in shown_statuses:
        legend.append(("UNKNOWN", "Unknown"))
    legend_width = min(112, (width - 44) // len(legend))
    for index, (status, label) in enumerate(legend):
        x = (width - len(legend) * legend_width) // 2 + index * legend_width
        fill, ink = STYLES[status]
        draw.rounded_rectangle((x, height - 79, x + 17, height - 62), radius=4, fill=fill, outline=ink, width=2)
        draw.text((x + 23, height - 70), label, font=font(13), fill=dark, anchor="lm")

    draw.text((center, height - 42), f"{available} of {len(seats)} seats available", font=font(17, bold=True), fill=dark, anchor="mm")
    draw.text((center, height - 18), "Availability can change before booking.", font=font(13), fill=quiet, anchor="mm")

    output = BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


def save_seat_layout(image: bytes, destination: str | Path) -> Path:
    """Save a rendered PNG when a caller needs a file."""
    path = Path(destination)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(image)
    return path
