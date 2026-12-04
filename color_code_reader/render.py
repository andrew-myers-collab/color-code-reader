"""Draw a strip of color patches."""
from . import codec
from .image import Image

MIN_PATCH = 4


def draw_colors(colors, px):
    """One strip, one RGB color per patch, each patch px by px."""
    if px < 1:
        raise ValueError("patch size must be 1 or more")
    row = b"".join(bytes(c) * px for c in colors)
    return Image(len(colors) * px, px, row * px)


def render_symbols(symbols, px=16):
    colors = [codec.PALETTE[s] for s in codec.strip_symbols(symbols)]
    return draw_colors(colors, px)


def render_text(text, px=16):
    if px < MIN_PATCH:
        raise ValueError("patch size must be %d or more" % MIN_PATCH)
    return render_symbols(codec.text_symbols(text), px)
