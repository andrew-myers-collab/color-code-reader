"""Command line: encode, decode, inspect, degrade, demo."""
import argparse
import json
import sys
from pathlib import Path

from . import checks, codec, degrade, image, reader, render

ROOT = Path(__file__).resolve().parent.parent


class UsageError(Exception):
    """Exit code 2: bad arguments or a file that cannot be opened."""


def _analyze_file(path):
    try:
        img = image.load(path)
    except image.ImageError as err:
        a = reader.Analysis()
        a.findings.append(checks.make("DEC001", "Image cannot be read: %s." % err))
        return a
    except OSError as err:
        raise UsageError("cannot read %s: %s" % (path, err.strerror or err))
    return reader.analyze(img)


def _fmt(value, spec):
    return "n/a" if value is None else format(value, spec)


def cmd_decode(args):
    a = _analyze_file(args.image)
    if args.speak:
        if a.ok:
            print(a.text)
        else:
            print(checks.speak_sentence(a.findings))
        return 0 if a.ok else 1
    if args.format == "json":
        out = {
            "text": a.text if a.ok else None, "ok": a.ok, "patches": a.n,
            "patch_width": None if a.patch_width is None else round(a.patch_width, 2),
            "symbols": a.d, "checksum": a.checksum,
            "white_ratio": None if a.white_ratio is None else round(a.white_ratio, 2),
            "findings": [f.as_dict() for f in a.findings],
        }
        print(json.dumps(out, indent=2, ensure_ascii=False))
        return 0 if a.ok else 1
    print("text: %s" % (a.text if a.ok else "(not decoded)"))
    print("patches: %s, patch width: %s px, data symbols: %s, checksum: %s" % (
        _fmt(a.n, "d"), _fmt(a.patch_width, ".1f"), _fmt(a.d, "d"), a.checksum))
    print("light: white ratio %s, low-confidence patches: %d" % (
        _fmt(a.white_ratio, ".2f"), a.low_confidence()))
    for f in a.findings:
        print(f.line())
    return 0 if a.ok else 1


def cmd_inspect(args):
    a = _analyze_file(args.image)
    for p in a.patches:
        print("%d %s %s %s %d %s %.2f" % (
            p.index, p.role, ",".join("%d" % round(v) for v in p.raw),
            ",".join("%.2f" % v for v in p.norm), p.symbol, p.name, p.margin))
    for f in a.findings:
        print(f.line())
    return 0 if a.ok else 1


def cmd_encode(args):
    if (args.text is None) == (args.infile is None):
        raise UsageError("give the text or --in FILE, not both and not neither")
    if args.patch < render.MIN_PATCH:
        raise UsageError("--patch must be %d or more" % render.MIN_PATCH)
    if Path(args.out).suffix.lower() not in (".png", ".ppm"):
        raise UsageError("--out must end in .png or .ppm")
    text = args.text
    if args.infile is not None:
        try:
            text = Path(args.infile).read_bytes().decode("utf-8")
        except (OSError, UnicodeDecodeError) as err:
            raise UsageError("cannot read %s: %s" % (args.infile, err))
        if text.endswith("\r\n"):
            text = text[:-2]
        elif text.endswith("\n"):
            text = text[:-1]
    try:
        img = render.render_text(text, args.patch)
    except checks.CheckError as err:
        print(err.finding.line(), file=sys.stderr)
        return 1
    try:
        image.save(args.out, img)
    except OSError as err:
        raise UsageError("cannot write %s: %s" % (args.out, err.strerror or err))
    print("wrote %s (%d patches, %d x %d px)" % (
        args.out, img.width // args.patch, img.width, img.height))
    return 0


def _cast(value):
    try:
        parts = [float(v) for v in value.split(",")]
    except ValueError:
        parts = []
    if len(parts) != 3:
        raise argparse.ArgumentTypeError("use three numbers, for example 1,0.8,0.6")
    return tuple(parts)


def cmd_degrade(args):
    if args.scale <= 0:
        raise UsageError("--scale must be more than 0")
    if args.noise < 0:
        raise UsageError("--noise must be 0 or more")
    if Path(args.out).suffix.lower() not in (".png", ".ppm"):
        raise UsageError("--out must end in .png or .ppm")
    try:
        img = image.load(args.image)
    except image.ImageError as err:
        raise UsageError("cannot read %s: %s" % (args.image, err))
    except OSError as err:
        raise UsageError("cannot read %s: %s" % (args.image, err.strerror or err))
    out = degrade.degrade(img, args.gain_from, args.gain_to, args.cast,
                          args.offset, args.noise, args.seed, args.scale)
    try:
        image.save(args.out, out)
    except OSError as err:
        raise UsageError("cannot write %s: %s" % (args.out, err.strerror or err))
    print("wrote %s (%d x %d px)" % (args.out, out.width, out.height))
    return 0


def cmd_demo(_args):
    files = []
    for folder in ("clean", "light"):
        files += sorted((ROOT / "samples" / folder).glob("*.*"))
    if not files:
        raise UsageError("no sample files found in %s" % (ROOT / "samples"))
    good = 0
    for path in files:
        rel = path.relative_to(ROOT).as_posix()
        a = _analyze_file(path)
        if a.ok:
            good += 1
            print('%s  OK  "%s"  white ratio %.2f  low-confidence %d' % (
                rel, a.text, a.white_ratio, a.low_confidence()))
        else:
            ids = ",".join(f.id for f in a.findings if f.severity == "error")
            print("%s  FAILED  %s" % (rel, ids))
    print("%d of %d read" % (good, len(files)))
    return 0 if good == len(files) else 1


def build_parser():
    ap = argparse.ArgumentParser(
        prog="color_code_reader",
        description="Encode text as a strip of color patches and read it back.")
    sub = ap.add_subparsers(dest="command", required=True)

    p = sub.add_parser("encode", help="write a strip image")
    p.add_argument("text", nargs="?")
    p.add_argument("--in", dest="infile", metavar="FILE")
    p.add_argument("--out", required=True, metavar="OUT.png|OUT.ppm")
    p.add_argument("--patch", type=int, default=16, metavar="PX")
    p.set_defaults(func=cmd_encode)

    p = sub.add_parser("decode", help="read a strip image")
    p.add_argument("image")
    p.add_argument("--format", choices=["text", "json"], default="text")
    p.add_argument("--speak", action="store_true",
                   help="print only the text, or one plain sentence on failure")
    p.set_defaults(func=cmd_decode)

    p = sub.add_parser("inspect", help="print one line per patch")
    p.add_argument("image")
    p.set_defaults(func=cmd_inspect)

    p = sub.add_parser("degrade", help="simulate uneven light, noise, and scale")
    p.add_argument("image")
    p.add_argument("--out", required=True)
    p.add_argument("--gain-from", type=float, default=1.0)
    p.add_argument("--gain-to", type=float, default=1.0)
    p.add_argument("--cast", type=_cast, default=(1.0, 1.0, 1.0), metavar="R,G,B")
    p.add_argument("--offset", type=float, default=0.0)
    p.add_argument("--noise", type=int, default=0)
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--scale", type=float, default=1.0)
    p.set_defaults(func=cmd_degrade)

    p = sub.add_parser("demo", help="decode the sample files")
    p.set_defaults(func=cmd_demo)
    return ap


def main(argv=None):
    try:
        sys.stdout.reconfigure(encoding="utf-8")  # decoded text can be any Unicode
    except (AttributeError, ValueError):
        pass
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except UsageError as err:
        print("error: %s" % err, file=sys.stderr)
        return 2
