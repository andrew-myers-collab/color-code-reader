"""Find the strip, correct the light, and read the patches."""
import bisect
import math
from dataclasses import dataclass, field
from typing import List, Optional

from . import checks, codec

LUMA = (0.2126, 0.7152, 0.0722)  # BT.709 weights, stored values, no linearization
MIN_CONTRAST = 40
MIN_REF_RANGE = 20
LOW_MARGIN = 0.15
MAX_WHITE_RATIO = 2.0


@dataclass
class Patch:
    index: int
    role: str
    raw: tuple
    norm: tuple
    symbol: int
    margin: float

    @property
    def name(self):
        return codec.NAMES[self.symbol]


@dataclass
class Analysis:
    findings: list = field(default_factory=list)
    patches: List[Patch] = field(default_factory=list)
    n: Optional[int] = None
    patch_width: Optional[float] = None
    d: Optional[int] = None
    white_ratio: Optional[float] = None
    text: Optional[str] = None
    checksum: str = "fail"

    @property
    def ok(self):
        return not any(f.severity == "error" for f in self.findings)

    def low_confidence(self):
        return sum(1 for f in self.findings if f.id == "DEC010")


def _rows(img):
    """Middle 50% of the rows."""
    r0, r1 = img.height // 4, img.height - img.height // 4
    if r1 <= r0:
        r0, r1 = 0, img.height
    return range(r0, r1)


def column_profile(img):
    """Luminance of each column, averaged over the middle rows."""
    rows = _rows(img)
    r = [0.0] * img.width
    g = [0.0] * img.width
    b = [0.0] * img.width
    for y in rows:
        row = img.row(y)
        for x in range(img.width):
            r[x] += row[3 * x]
            g[x] += row[3 * x + 1]
            b[x] += row[3 * x + 2]
    k = len(rows)
    return [(LUMA[0] * r[x] + LUMA[1] * g[x] + LUMA[2] * b[x]) / k
            for x in range(img.width)]


def find_patch_width(profile):
    """Patch width p0 from the four sync edges, or raise DEC002."""
    def fail(msg):
        raise checks.CheckError(checks.make("DEC002", msg))

    quarter = profile[:max(1, len(profile) // 4)]
    hi, lo = max(quarter), min(quarter)
    if hi - lo < MIN_CONTRAST:
        fail("Not enough contrast at the start of the strip.")
    t = (hi + lo) / 2
    state = quarter[0] >= t
    if not state:
        fail("The strip does not start with a white patch.")
    edges = []
    for x in range(1, len(quarter)):
        s = quarter[x] >= t
        if s != state:
            edges.append(x)
            state = s
    if len(edges) < 4:
        fail("Fewer than four sync edges found.")
    p0 = edges[3] / 4
    for k in range(4):
        if abs(edges[k] - (k + 1) * p0) > 0.25 * p0:
            fail("Sync edges are not evenly spaced.")
    return p0


def patch_layout(width, p0):
    """Return (N, p, D) or raise DEC003."""
    n = round(width / p0)
    if abs(width / p0 - n) > 0.25:
        raise checks.CheckError(checks.make(
            "DEC003", "Image width is not a whole number of patches."))
    d = codec.data_count(n)
    if d is None:
        raise checks.CheckError(checks.make(
            "DEC003", "A strip of %d patches is not a valid layout." % n))
    return n, width / n, d


def sample_patches(img, n, p):
    """Mean RGB of the middle half of each patch."""
    rows = _rows(img)
    out = []
    for i in range(n):
        c0 = round((i + 0.25) * p)
        c1 = min(img.width, max(c0 + 1, round((i + 0.75) * p)))
        c0 = min(c0, c1 - 1)
        sums = [0, 0, 0]
        for y in rows:
            row = img.row(y)
            for x in range(c0, c1):
                for c in range(3):
                    sums[c] += row[3 * x + c]
        k = len(rows) * (c1 - c0)
        out.append(tuple(s / k for s in sums))
    return out


def interp(points, x):
    """Linear interpolation over sorted (position, value) points.
    Outside the range, use the nearest end value."""
    xs = [p[0] for p in points]
    if x <= xs[0]:
        return points[0][1]
    if x >= xs[-1]:
        return points[-1][1]
    j = bisect.bisect_right(xs, x)
    (x0, y0), (x1, y1) = points[j - 1], points[j]
    return y0 + (y1 - y0) * (x - x0) / (x1 - x0)


def luminance(rgb):
    return sum(w * v for w, v in zip(LUMA, rgb))


def analyze(img):
    a = Analysis()
    try:
        p0 = find_patch_width(column_profile(img))
        n, p, d = patch_layout(img.width, p0)
    except checks.CheckError as err:
        a.findings.append(err.finding)
        return a
    a.n, a.patch_width, a.d = n, p, d
    roles = codec.layout(d)
    raw = sample_patches(img, n, p)
    pos = [(i + 0.5) * p for i in range(n)]
    white = sorted({0, 2, n - 1} | {i for i, r in enumerate(roles) if r == "REF"})
    black = [1, 3, n - 2]

    patches = []
    dark = None
    for i in range(n):
        w = [interp([(pos[j], raw[j][c]) for j in white], pos[i]) for c in range(3)]
        k = [interp([(pos[j], raw[j][c]) for j in black], pos[i]) for c in range(3)]
        if dark is None and any(w[c] - k[c] < MIN_REF_RANGE for c in range(3)):
            dark = i
        v = tuple((raw[i][c] - k[c]) / max(w[c] - k[c], 1.0) for c in range(3))
        bits = [1 if x >= 0.5 else 0 for x in v]
        sym = bits[0] * 4 + bits[1] * 2 + bits[2]
        margin = min(abs(x - 0.5) for x in v)
        patches.append(Patch(i, roles[i], raw[i], v, sym, margin))
    a.patches = patches

    if dark is not None:
        a.findings.append(checks.make(
            "DEC004", "White reference is too dark near patch %d." % dark, dark))
    for pt in patches:
        if pt.role == "DATA" and pt.margin < LOW_MARGIN:
            a.findings.append(checks.make(
                "DEC010", "Low confidence at patch %d (margin %.2f)."
                % (pt.index, pt.margin), pt.index))

    frame = codec.unframe([pt.symbol for pt in patches if pt.role == "DATA"])
    if frame.status == "length":
        a.findings.append(checks.make(
            "DEC005", "Length does not fit the strip: %d bits needed, %d bits "
            "available." % (frame.needed, frame.have)))
    elif frame.status == "crc":
        a.findings.append(checks.make("DEC006", "Checksum does not match."))
    else:
        a.checksum = "ok"
        try:
            a.text = frame.payload.decode("utf-8")
        except UnicodeDecodeError:
            a.findings.append(checks.make("DEC007", "Payload is not valid UTF-8."))

    whites = [luminance(raw[i]) for i in white]
    a.white_ratio = max(whites) / max(min(whites), 1e-9)
    if a.white_ratio > MAX_WHITE_RATIO:
        a.findings.append(checks.make(
            "DEC011", "Strong uneven light: white ratio %.2f." % a.white_ratio))
    a.findings.sort(key=lambda f: (f.id, f.patch or 0))
    return a
