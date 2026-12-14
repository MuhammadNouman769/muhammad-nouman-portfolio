"""Turns one PDF page into a watermarked JPEG, so the reader never receives the PDF itself."""
import io
from urllib.parse import urlparse

import pymupdf
from django.conf import settings
from PIL import Image, ImageDraw, ImageFont

WIDTH = 1100


def page_count(path):
    try:
        with pymupdf.open(path) as doc:
            return 0 if doc.needs_pass else doc.page_count
    except Exception:  # damaged or unreadable file
        return 0


def render(path, number):
    """JPEG bytes of page `number` (starting at 1)."""
    with pymupdf.open(path) as doc:
        page = doc[number - 1]
        zoom = WIDTH / page.rect.width
        pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
    img = Image.frombytes('RGB', (pix.width, pix.height), pix.samples).convert('RGBA')

    mark = urlparse(settings.SITE_URL).netloc or settings.SITE_NAME
    font = ImageFont.load_default(size=34)
    side = int((img.width ** 2 + img.height ** 2) ** 0.5)
    layer = Image.new('RGBA', (side, side), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    step = int(draw.textlength(mark, font=font)) + 160
    for row, y in enumerate(range(0, side, 260)):
        for x in range(-(row % 2) * step // 2, side, step):
            draw.text((x, y), mark, font=font, fill=(110, 110, 110, 45))
    layer = layer.rotate(30)
    left, top = (side - img.width) // 2, (side - img.height) // 2
    img.alpha_composite(layer.crop((left, top, left + img.width, top + img.height)))

    out = io.BytesIO()
    img.convert('RGB').save(out, 'JPEG', quality=78, optimize=True)
    return out.getvalue()
