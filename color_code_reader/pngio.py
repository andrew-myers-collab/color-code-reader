"""Read and write PNG with the standard library only."""
import struct
import zlib

from .image import Image, ImageError

SIGNATURE = b"\x89PNG\r\n\x1a\n"
MAX_PIXELS = 50_000_000


def _chunk(kind, body):
    crc = zlib.crc32(kind + body) & 0xFFFFFFFF
    return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", crc)


def encode_png(img):
    """Color type 2, depth 8, filter 0 on every row."""
    raw = bytearray()
    for y in range(img.height):
        raw.append(0)
        raw += img.row(y)
    header = struct.pack(">IIBBBBB", img.width, img.height, 8, 2, 0, 0, 0)
    return (SIGNATURE + _chunk(b"IHDR", header)
            + _chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + _chunk(b"IEND", b""))


def _chunks(data):
    """Yield (type, body) and check every chunk CRC."""
    pos = 8
    while pos < len(data):
        if pos + 12 > len(data):
            raise ImageError("PNG chunk is cut off")
        length, kind = struct.unpack(">I4s", data[pos:pos + 8])
        end = pos + 8 + length
        if end + 4 > len(data):
            raise ImageError("PNG chunk is cut off")
        body = data[pos + 8:end]
        (crc,) = struct.unpack(">I", data[end:end + 4])
        if zlib.crc32(kind + body) & 0xFFFFFFFF != crc:
            raise ImageError("bad CRC in PNG chunk " + kind.decode("latin-1"))
        yield kind, body
        if kind == b"IEND":
            return
        pos = end + 4
    raise ImageError("PNG has no IEND chunk")


def _paeth(a, b, c):
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    return b if pb <= pc else c


def unfilter(raw, width, height, bpp):
    """Undo PNG filters None, Sub, Up, Average, Paeth for each row."""
    stride = width * bpp
    out = bytearray()
    prev = bytearray(stride)
    pos = 0
    for _ in range(height):
        ftype = raw[pos]
        line = bytearray(raw[pos + 1:pos + 1 + stride])
        pos += 1 + stride
        if ftype == 1:
            for i in range(bpp, stride):
                line[i] = (line[i] + line[i - bpp]) & 255
        elif ftype == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 255
        elif ftype == 3:
            for i in range(stride):
                left = line[i - bpp] if i >= bpp else 0
                line[i] = (line[i] + ((left + prev[i]) >> 1)) & 255
        elif ftype == 4:
            for i in range(stride):
                left = line[i - bpp] if i >= bpp else 0
                upleft = prev[i - bpp] if i >= bpp else 0
                line[i] = (line[i] + _paeth(left, prev[i], upleft)) & 255
        elif ftype != 0:
            raise ImageError("bad PNG filter type %d" % ftype)
        out += line
        prev = line
    return out


def decode_png(data):
    if data[:8] != SIGNATURE:
        raise ImageError("bad PNG signature")
    header = None
    idat = bytearray()
    for kind, body in _chunks(data):
        if header is None:
            if kind != b"IHDR" or len(body) != 13:
                raise ImageError("PNG must start with an IHDR chunk")
            header = struct.unpack(">IIBBBBB", body)
        elif kind == b"IDAT":
            idat += body
    width, height, depth, ctype, comp, filt, interlace = header
    if depth != 8:
        raise ImageError("only 8-bit PNG is supported")
    if ctype not in (2, 6):
        raise ImageError("only RGB and RGBA PNG are supported")
    if interlace != 0:
        raise ImageError("interlaced PNG is not supported")
    if comp != 0 or filt != 0:
        raise ImageError("unknown PNG compression or filter method")
    if width < 1 or height < 1 or width * height > MAX_PIXELS:
        raise ImageError("PNG size is not supported")
    bpp = 3 if ctype == 2 else 4
    expected = height * (1 + width * bpp)
    try:
        raw = zlib.decompressobj().decompress(bytes(idat), expected + 1)
    except zlib.error:
        raise ImageError("PNG image data is damaged")
    if len(raw) != expected:
        raise ImageError("PNG image data has the wrong size")
    pixels = unfilter(raw, width, height, bpp)
    if bpp == 4:
        rgb = bytearray(width * height * 3)
        for c in range(3):
            rgb[c::3] = pixels[c::4]
        pixels = rgb
    return Image(width, height, pixels)
