"""Image helpers that do not need access to the desktop."""

from io import BytesIO
from pathlib import Path

from PIL import Image


def dhash(img_bytes: bytes, size: int = 8) -> int:
    """Compare adjacent brightness levels in each row, left to right."""
    with Image.open(BytesIO(img_bytes)) as image:
        pixels = image.convert('L').resize((size + 1, size), Image.Resampling.LANCZOS)
    result = 0
    for y in range(size):
        for x in range(size):
            result = (result << 1) | (pixels.getpixel((x, y)) > pixels.getpixel((x + 1, y)))
    return result


def hamming(a: int, b: int) -> int:
    return (a ^ b).bit_count()


def scale_point(x, y, shot_w, shot_h, screen_w, screen_h) -> tuple[int, int]:
    return round(x * screen_w / shot_w), round(y * screen_h / shot_h)


def make_thumb(path: str | Path, max_w: int = 480) -> bytes:
    with Image.open(path) as image:
        image.thumbnail((max_w, image.height), Image.Resampling.LANCZOS)
        output = BytesIO()
        image.convert('RGB').save(output, format='JPEG', quality=80)
        return output.getvalue()
