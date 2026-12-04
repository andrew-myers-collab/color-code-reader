"""Bit stream, symbols, and patch layout."""
import zlib
from collections import namedtuple

from . import checks

MAX_BYTES = 1024
# Symbol = R bit * 4 + G bit * 2 + B bit. Channel value is 0 or 255.
PALETTE = [(0, 0, 0), (0, 0, 255), (0, 255, 0), (0, 255, 255),
           (255, 0, 0), (255, 0, 255), (255, 255, 0), (255, 255, 255)]
NAMES = ["black", "blue", "green", "cyan", "red", "magenta", "yellow", "white"]
BLACK, WHITE = 0, 7

Frame = namedtuple("Frame", "status payload needed have")


def frame_symbols(data):
    """Length, bytes, CRC-32, zero padding, as 3-bit symbols."""
    bits = format(len(data), "016b")
    bits += "".join(format(b, "08b") for b in data)
    bits += format(zlib.crc32(data) & 0xFFFFFFFF, "032b")
    bits += "0" * (-len(bits) % 3)
    return [int(bits[i:i + 3], 2) for i in range(0, len(bits), 3)]


def text_symbols(text):
    """Symbols for UTF-8 text. Raises CheckError ENC001 above 1024 bytes."""
    data = text.encode("utf-8")
    if len(data) > MAX_BYTES:
        raise checks.CheckError(checks.make(
            "ENC001", "Text is %d bytes. The limit is %d bytes."
            % (len(data), MAX_BYTES)))
    return frame_symbols(data)


def patch_count(d):
    """Patches for D data symbols: 4 sync, one REF per 8, 2 end."""
    return 6 + d + -(-d // 8)


def data_count(n):
    """Inverse of patch_count. Returns None when no D gives N."""
    m = n - 6
    if m < 1 or m % 9 == 1:
        return None
    return m - -(-m // 9)


def layout(d):
    """Role of each patch: SYNC, REF, DATA, END."""
    roles = ["SYNC"] * 4
    left = d
    while left > 0:
        k = min(8, left)
        roles.append("REF")
        roles += ["DATA"] * k
        left -= k
    return roles + ["END", "END"]


def strip_symbols(symbols):
    """Symbol of every patch, including sync, reference, and end patches."""
    roles = layout(len(symbols))
    data = iter(symbols)
    out = []
    for i, role in enumerate(roles):
        if role == "SYNC":
            out.append(WHITE if i % 2 == 0 else BLACK)
        elif role == "REF":
            out.append(WHITE)
        elif role == "DATA":
            out.append(next(data))
        else:  # END is black, then white
            out.append(BLACK if i == len(roles) - 2 else WHITE)
    return out


def data_patch_index(d, k):
    """Patch index of the k-th data symbol (k counts from 0)."""
    return [i for i, r in enumerate(layout(d)) if r == "DATA"][k]


def unframe(symbols):
    """Check the frame. Returns Frame(status, payload, needed, have)."""
    have = 3 * len(symbols)
    bits = "".join(format(s, "03b") for s in symbols)
    if have < 16:
        return Frame("length", None, 16, have)
    length = int(bits[:16], 2)
    needed = 48 + 8 * length
    if needed > have or have - needed > 2:
        return Frame("length", None, needed, have)
    payload = bytes(int(bits[16 + 8 * i:24 + 8 * i], 2) for i in range(length))
    crc = int(bits[16 + 8 * length:48 + 8 * length], 2)
    if zlib.crc32(payload) & 0xFFFFFFFF != crc:
        return Frame("crc", payload, needed, have)
    return Frame("ok", payload, needed, have)
