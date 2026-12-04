"""Shared helpers for the tests."""
import contextlib
import io
import struct
import zlib
from pathlib import Path

from color_code_reader import cli

ROOT = Path(__file__).resolve().parent.parent
SAMPLES = ROOT / "samples"
SIG = b"\x89PNG\r\n\x1a\n"


def chunk(kind, body):
    crc = zlib.crc32(kind + body) & 0xFFFFFFFF
    return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", crc)


def png_from_raw(width, height, raw, ctype=2, depth=8, interlace=0):
    """Build a PNG from raw filtered scanlines (filter byte included)."""
    ihdr = struct.pack(">IIBBBBB", width, height, depth, ctype, 0, 0, interlace)
    return (SIG + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw))
            + chunk(b"IEND", b""))


def run_cli(*argv):
    """Run the CLI in-process. Returns (exit code, stdout, stderr)."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = cli.main([str(a) for a in argv])
        except SystemExit as exc:  # argparse exits with 2
            code = exc.code
    return code, out.getvalue(), err.getvalue()
