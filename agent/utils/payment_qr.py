"""Render a demo payment QR as PNG bytes."""

from decimal import Decimal
from io import BytesIO

import qrcode
from PIL import Image, ImageDraw

from utils.seat_layout import fitted_text, font


def render_mock_payment_qr(booking_reference: str, total: float) -> bytes:
    """Encode a demo receipt request with no payment URL or internal IDs."""
    amount = Decimal(str(total))
    if not amount.is_finite() or amount <= 0:
        raise ValueError("A positive payment amount is required.")
    payload = (
        "CineAgent mock payment\n"
        f"Booking reference: {booking_reference}\n"
        f"Amount: INR {amount:,.2f}\n"
        "Demo only. No money will be charged."
    )
    code = qrcode.QRCode(box_size=6, border=4)
    code.add_data(payload)
    code.make(fit=True)
    output = BytesIO()
    code.make_image(fill_color="black", back_color="white").save(output, format="PNG")
    return output.getvalue()



def render_mock_payment_card(booking_reference: str, total: float) -> bytes:
    """Return the QR in a payment card with a visible rupee amount."""
    qr_data = render_mock_payment_qr(booking_reference, total)
    width, height = 540, 635
    image = Image.new("RGB", (width, height), "#E8EDEA")
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((18, 18, 522, 617), radius=27, fill="#FCFAF3")
    draw.rounded_rectangle((18, 18, 522, 96), radius=27, fill="#142B36")
    draw.rectangle((18, 68, 522, 96), fill="#142B36")
    draw.text((270, 57), "CINEAGENT  ·  MOCK PAYMENT", font=font(21, bold=True),
              fill="#FFFFFF", anchor="mm")
    fitted_text(draw, (270, 148), f"₹{Decimal(str(total)):,.2f}", 450, 53, fill="#142B36", bold=True)
    fitted_text(draw, (270, 199), f"Booking {booking_reference}", 450, 21, fill="#42615B")
    draw.rounded_rectangle((110, 229, 430, 549), radius=16, fill="#FFFFFF")
    with Image.open(BytesIO(qr_data)) as qr:
        qr = qr.convert("RGB")
        image.paste(qr, ((width - qr.width) // 2, 229 + (320 - qr.height) // 2))
    draw.text((270, 581), "Demo only · No money will be charged", font=font(17),
              fill="#42615B", anchor="mm")
    output = BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()
