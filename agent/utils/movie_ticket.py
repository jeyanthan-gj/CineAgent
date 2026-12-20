"""Generate a CineAgent demo admission ticket from a confirmed booking."""

from datetime import date
from io import BytesIO
from textwrap import wrap

from PIL import Image, ImageDraw, ImageOps

from utils.seat_layout import fitted_text, font

import qrcode


def render_movie_ticket(booking: dict, *, poster: bytes | None = None) -> bytes:
    """Return a ticket PNG with a demo QR containing its public reference."""
    if booking["status"] != "CONFIRMED":
        raise ValueError("A confirmed booking is required to create a ticket.")

    reference = booking["booking_reference"]
    seats = wrap(", ".join(booking["seat_codes"]), width=42, break_long_words=False)
    title = wrap(booking["movie_title"], width=22 if poster else 26)
    hero_height = max(42 * len(title), 133) if poster else 55 * len(title)
    day = date.fromisoformat(booking["show_date"]).strftime("%a, %d %b %Y")
    width = 660
    content_bottom = 393 + hero_height + 32 * max(1, len(seats))
    height = content_bottom + 340
    background, navy, paper = "#E8E9E6", "#142B36", "#FCFAF3"
    ink, quiet, accent = "#142B36", "#4D6266", "#246F62"
    image = Image.new("RGB", (width, height), background)
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((20, 20, 640, height - 20), radius=28, fill=paper)
    draw.rounded_rectangle((20, 20, 640, 119), radius=28, fill=navy)
    draw.rectangle((20, 91, 640, 119), fill=navy)
    draw.text((53, 69), "CINEAGENT", font=font(24, bold=True), fill="#FFFFFF", anchor="lm")
    draw.rounded_rectangle((461, 51, 605, 87), radius=17, fill="#A8DFCA")
    draw.text((533, 69), "DEMO TICKET", font=font(14, bold=True), fill=navy, anchor="mm")

    if poster:
        with Image.open(BytesIO(poster)) as artwork:
            cover = ImageOps.fit(artwork.convert("RGB"), (148, 222))
        mask = Image.new("L", cover.size)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, 147, 221), radius=13, fill=255)
        image.paste(cover, (54, 146), mask)
        center, frame, title_size, line_height = 415, 362, 39, 42
    else:
        center, frame, title_size, line_height = 330, 530, 49, 55

    y = 151
    for line in title:
        fitted_text(draw, (center, y + 19), line, frame, title_size, fill=ink, bold=True)
        y += line_height
    fitted_text(draw, (center, y + 22), booking["theatre_name"], frame, 30, fill=accent, bold=True)
    fitted_text(draw, (center, y + 61), booking.get("screen_name") or "Cinema screen", frame, 22, fill=quiet)
    y = 151 + hero_height
    draw.line((55, y + 95, 605, y + 95), fill="#D7DDD7", width=2)

    def detail(x, label, value):
        draw.text((x, y + 124), label, fill=quiet, font=font(15, bold=True))
        fitted_text(draw, (x + 115, y + 164), value, 232, 26, fill=ink, bold=True)

    draw.text((55, y + 124), "SHOWTIME  ·  IST", fill=quiet, font=font(15, bold=True))
    draw.text((55, y + 148), day, fill=ink, font=font(19, bold=True))
    draw.text((55, y + 174), booking["show_time"], fill=ink, font=font(19, bold=True))
    detail(358, "MOCK TOTAL", f"₹{booking['total']:,.2f}")
    draw.text((55, y + 198), f"SEATS  ·  {len(booking['seat_codes'])}", fill=quiet, font=font(15, bold=True))
    for index, line in enumerate(seats):
        fitted_text(draw, (330, y + 236 + 32 * index), line, 535, 27, fill=ink, bold=True)

    for x in range(44, 622, 17):
        draw.line((x, content_bottom, x + 8, content_bottom), fill="#80958F", width=2)
    for x in (20, 640):
        draw.ellipse((x - 13, content_bottom - 13, x + 13, content_bottom + 13), fill=background)

    code = qrcode.QRCode(box_size=5, border=4)
    code.add_data(f"CineAgent demo admission ticket\nBooking reference: {reference}\nDemo only. No venue admission.")
    code.make(fit=True)
    qr = code.make_image(fill_color="black", back_color="white").convert("RGB")
    image.paste(qr, (53, content_bottom + 27))
    text_x = 53 + qr.width + 25
    center_x = (text_x + 610) // 2
    draw.text((text_x, content_bottom + 75), "BOOKING REFERENCE", fill=quiet, font=font(14, bold=True))
    fitted_text(draw, (center_x, content_bottom + 112), reference, 610 - text_x, 30, fill=ink, bold=True)
    draw.text((text_x, content_bottom + 147), "Demo QR", fill=quiet, font=font(19))
    fitted_text(draw, (330, height - 43), "Demo only · Not valid for venue entry", 540, 17, fill=quiet)

    output = BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()
