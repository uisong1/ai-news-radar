"""Pillow로 카드 한 장을 그린다(얇은 바깥 층). 줄바꿈·크기 계산은 layout.py."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from urllib.parse import urlparse

from PIL import Image, ImageDraw, ImageFont

from . import style
from .layout import Card, fit_font_size, strip_marks


@lru_cache(maxsize=32)
def _font(path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size)


def _measure_for(size: int):
    font = _font(str(style.FONT_BOLD), size)
    return lambda s: font.getlength(s)


def _domain(url: str) -> str:
    host = urlparse(url).netloc
    return host[4:] if host.startswith("www.") else host


def _paste_image(canvas: Image.Image, path: Path, box: tuple[int, int, int, int]) -> int:
    """box 안에 비율 유지로 넣고, 넣은 그림의 아래 y를 돌려준다."""
    x0, y0, x1, y1 = box
    with Image.open(path) as src:
        img = src.convert("RGB")
    img.thumbnail((x1 - x0, y1 - y0))
    x = x0 + (x1 - x0 - img.width) // 2
    canvas.paste(img, (x, y0))
    return y0 + img.height


def render_card(card: Card, total: int, variant: str, sources: tuple[str, ...],
                image_path: Path | None) -> Image.Image:
    v = style.VARIANTS[variant]
    canvas = Image.new("RGB", (style.WIDTH, style.HEIGHT), v["bg"])
    draw = ImageDraw.Draw(canvas)
    small = _font(str(style.FONT_BOLD), 40)
    tiny = _font(str(style.FONT_REGULAR), 34)

    # 위: 채널 이름, 쪽 번호, 강조 막대
    draw.text((style.MARGIN_X, 150), style.BRAND, font=small, fill=v["ink"])
    page = f"{card.number} / {total}"
    draw.text((style.WIDTH - style.MARGIN_X - small.getlength(page), 150), page, font=small, fill=v["mute"])
    draw.rectangle((style.MARGIN_X, 222, style.MARGIN_X + 96, 230), fill=v["accent"])

    has_image = image_path is not None
    bottom = style.TEXT_BOTTOM_WITH_IMAGE if has_image else style.TEXT_BOTTOM
    if card.basis_note:
        bottom -= 110
    sizes = style.TITLE_SIZES if card.number == 1 else style.BODY_SIZES
    box_w = style.WIDTH - 2 * style.MARGIN_X
    size, lines = fit_font_size(strip_marks(card.text), (box_w, bottom - style.TEXT_TOP), sizes,
                                _measure_for, style.LINE_SPACING)
    font = _font(str(style.FONT_BOLD), size)
    step = size * style.LINE_SPACING
    block_h = step * len(lines)
    y = style.TEXT_TOP if has_image else style.TEXT_TOP + (bottom - style.TEXT_TOP - block_h) / 2
    for line in lines:
        width = font.getlength(line)
        x = (style.WIDTH - width) / 2 if v["align"] == "center" else style.MARGIN_X
        draw.text((x, y), line, font=font, fill=v["ink"])
        y += step

    if card.basis_note:
        label = card.basis_note
        pad_x, pill_h = 28, 72
        pill_w = small.getlength(label) + 2 * pad_x
        px = (style.WIDTH - pill_w) / 2 if v["align"] == "center" else style.MARGIN_X
        py = y + 30
        draw.rounded_rectangle((px, py, px + pill_w, py + pill_h), radius=36, outline=v["accent"], width=4)
        draw.text((px + pad_x, py + 14), label, font=small, fill=v["accent"])

    if has_image:
        _paste_image(canvas, image_path, style.IMAGE_BOX)

    if sources:
        note = "출처: " + ", ".join(dict.fromkeys(_domain(u) for u in sources))
        draw.text((style.MARGIN_X, style.HEIGHT - 260), note[:60], font=tiny, fill=v["mute"])
    return canvas
