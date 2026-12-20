"""Fetch and prepare catalogue artwork on the server."""

from io import BytesIO
from urllib.parse import urlsplit

import httpx
from PIL import Image, ImageDraw, ImageFont, ImageOps, UnidentifiedImageError


POSTER_SIZE = (240, 360)
MAX_DOWNLOAD = 5 * 1024 * 1024


def _encode(image: Image.Image) -> bytes:
    output = BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


def fetch_poster(url: str | None) -> bytes | None:
    """Return normalized artwork from the TMDB image host, or None."""
    if not url:
        return None
    try:
        parsed = urlsplit(url)
        if (
            parsed.scheme != "https"
            or parsed.hostname != "image.tmdb.org"
            or parsed.netloc != "image.tmdb.org"
            or not parsed.path.startswith("/t/p/")
            or not parsed.path.lower().endswith((".jpg", ".jpeg", ".png"))
        ):
            return None
        image_data = bytearray()
        with httpx.stream("GET", url, timeout=4.0, follow_redirects=False) as response:
            response.raise_for_status()
            for chunk in response.iter_bytes(chunk_size=65536):
                image_data.extend(chunk)
                if len(image_data) > MAX_DOWNLOAD:
                    return None
        with Image.open(BytesIO(image_data), formats=["JPEG", "PNG"]) as image:
            if image.width * image.height > 16_000_000:
                return None
            return _encode(ImageOps.pad(image.convert("RGB"), POSTER_SIZE, color="#172337"))
    except (httpx.HTTPError, ValueError, UnidentifiedImageError, Image.DecompressionBombError, OSError):
        return None


def placeholder_poster() -> bytes:
    image = Image.new("RGB", POSTER_SIZE, "#172337")
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((28, 48, 212, 309), radius=18, outline="#405774", width=2)
    draw.rounded_rectangle((77, 140, 163, 200), radius=9, outline="#9DB6D7", width=3)
    draw.polygon([(111, 154), (111, 186), (138, 170)], fill="#9DB6D7")
    draw.text((120, 238), "Poster unavailable", fill="#D7E4F6",
              font=ImageFont.load_default(size=15), anchor="mm")
    return _encode(image)
