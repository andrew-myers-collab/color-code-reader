"""Read PPM (P6 and P3) and write PPM (P6)."""
from .image import Image, ImageError

_SPACE = b" \t\r\n\x0b\x0c"


def _token(data, pos):
    """Return (token, new position). Skip white space and # comments."""
    n = len(data)
    while pos < n:
        if data[pos] in _SPACE:
            pos += 1
        elif data[pos] == 35:  # '#'
            while pos < n and data[pos] not in b"\r\n":
                pos += 1
        else:
            break
    start = pos
    while pos < n and data[pos] not in _SPACE and data[pos] != 35:
        pos += 1
    if start == pos:
        raise ImageError("PPM header is cut off")
    return data[start:pos], pos


def _int(token):
    try:
        return int(token)
    except ValueError:
        raise ImageError("bad number in PPM header")


def decode_pnm(data):
    magic = data[:2]
    if magic not in (b"P6", b"P3"):
        raise ImageError("bad PPM header")
    pos = 2
    values = []
    for _ in range(3):
        tok, pos = _token(data, pos)
        values.append(_int(tok))
    width, height, maxval = values
    if width < 1 or height < 1 or width * height > 50_000_000:
        raise ImageError("PPM size is not supported")
    if not 1 <= maxval <= 255:
        raise ImageError("PPM maxval must be 1 to 255")
    count = width * height * 3
    if magic == b"P6":
        raster = data[pos + 1:pos + 1 + count]  # one space after maxval
        if pos >= len(data) or len(raster) != count:
            raise ImageError("PPM pixel data is cut off")
        samples = list(raster)
    else:
        samples = []
        while len(samples) < count:
            tok, pos = _token(data, pos)
            samples.append(_int(tok))
    samples = [max(0, min(255, round(v * 255 / maxval))) for v in samples]
    return Image(width, height, bytes(samples))


def encode_ppm(img):
    return b"P6\n%d %d\n255\n" % (img.width, img.height) + bytes(img.data)
