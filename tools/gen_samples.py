"""Write all synthetic sample files from the package API.
Usage: python tools/gen_samples.py [OUT_DIR]   (default: samples)
"""
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from color_code_reader import codec, degrade, image, render  # noqa: E402

HELLO = "HELLO"
WORLD = "HELLO, WORLD"


def generate(out):
    out = Path(out)
    for sub in ("clean", "light", "defects"):
        (out / sub).mkdir(parents=True, exist_ok=True)

    hello = render.render_text(HELLO, 16)
    image.save(out / "clean/hello.png", hello)
    image.save(out / "clean/hello.ppm", hello)
    image.save(out / "clean/unicode.png", render.render_text("Room 4B - Café ✓", 12))

    world = render.render_text(WORLD, 16)
    light = {
        "gradient": dict(gain_from=1.0, gain_to=0.35),
        "cast": dict(cast=(1.0, 0.8, 0.6)),
        "offset": dict(offset=40, gain_from=0.8, gain_to=0.8),
        "noise": dict(noise=20, seed=7),
        "scaled": dict(scale=1.5),
        "combined": dict(gain_from=1.0, gain_to=0.45, cast=(1.0, 0.8, 0.6),
                         noise=15, seed=3, scale=1.25),
    }
    for name, params in light.items():
        image.save(out / ("light/%s.png" % name), degrade.degrade(world, **params))

    # Planted defects.
    symbols = codec.text_symbols(HELLO)
    flipped = list(symbols)
    flipped[10] = 7 - flipped[10]  # complement of data symbol 10
    image.save(out / "defects/flip.png", render.render_symbols(flipped, 16))

    image.save(out / "defects/truncated.png", hello.crop_columns(0, 33 * 16))
    image.save(out / "defects/dark.png", degrade.degrade(hello, gain_from=0.08, gain_to=0.08))
    (out / "defects/notpng.png").write_text("This is a text file, not an image.\n")

    png = bytearray((out / "clean/hello.png").read_bytes())
    at = png.index(b"IDAT")
    (length,) = struct.unpack(">I", png[at - 4:at])
    png[at + 4 + length] ^= 0x01  # change one byte of the IDAT CRC
    (out / "defects/badchunk.png").write_bytes(bytes(png))

    image.save(out / "defects/badutf8.png",
               render.render_symbols(codec.frame_symbols(b"\xff\xfe"), 16))

    d = len(symbols)
    colors = [codec.PALETTE[s] for s in codec.strip_symbols(symbols)]
    weak = codec.data_patch_index(d, 12)  # data symbol 12 is drawn with weak colors
    colors[weak] = tuple(155 if v else 100 for v in colors[weak])
    image.save(out / "defects/lowconf.png", render.draw_colors(colors, 16))


if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else ROOT / "samples"
    generate(target)
    print("samples written to %s" % target)
