"""Simulate uneven light, color cast, noise, and scale on an image."""
import random

from .image import Image


def degrade(img, gain_from=1.0, gain_to=1.0, cast=(1.0, 1.0, 1.0),
            offset=0.0, noise=0, seed=1, scale=1.0):
    """out = clamp(round(in * g(x) * cast + offset + n), 0, 255)."""
    if scale <= 0:
        raise ValueError("scale must be more than 0")
    if scale != 1.0:
        img = img.resize_nearest(scale)
    rng = random.Random(seed)
    w = img.width
    span = max(1, w - 1)
    src = img.data
    out = bytearray(len(src))
    i = 0
    for _y in range(img.height):
        for x in range(w):
            g = gain_from + (gain_to - gain_from) * x / span
            for c in range(3):
                n = rng.randint(-noise, noise) if noise else 0
                v = round(src[i] * g * cast[c] + offset + n)
                out[i] = 0 if v < 0 else 255 if v > 255 else v
                i += 1
    return Image(w, img.height, out)
