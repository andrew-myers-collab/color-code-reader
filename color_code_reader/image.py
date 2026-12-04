"""A small RGB image type, plus load and save by file type."""
from pathlib import Path


class ImageError(Exception):
    """The file is not a readable image (check DEC001)."""


class Image:
    """8-bit RGB image. `data` holds width * height * 3 bytes, row by row."""

    def __init__(self, width, height, data):
        if width < 1 or height < 1 or len(data) != width * height * 3:
            raise ValueError("bad image size")
        self.width = width
        self.height = height
        self.data = bytearray(data)

    def get(self, x, y):
        i = (y * self.width + x) * 3
        return tuple(self.data[i:i + 3])

    def set(self, x, y, rgb):
        i = (y * self.width + x) * 3
        self.data[i:i + 3] = bytes(rgb)

    def row(self, y):
        start = y * self.width * 3
        return self.data[start:start + self.width * 3]

    def crop_columns(self, x0, x1):
        """Return a copy with only the columns x0 to x1 - 1."""
        out = bytearray()
        for y in range(self.height):
            out += self.row(y)[x0 * 3:x1 * 3]
        return Image(x1 - x0, self.height, out)

    def resize_nearest(self, factor):
        """Resize by nearest neighbor. Output size is round(size * factor)."""
        nw = max(1, round(self.width * factor))
        nh = max(1, round(self.height * factor))
        cols = [min(self.width - 1, x * self.width // nw) for x in range(nw)]
        out = bytearray()
        for y in range(nh):
            row = self.row(min(self.height - 1, y * self.height // nh))
            for x in cols:
                out += row[x * 3:x * 3 + 3]
        return Image(nw, nh, out)

    def pixels(self):
        """Return all pixels as a list of RGB tuples (used by tests)."""
        d = self.data
        return [tuple(d[i:i + 3]) for i in range(0, len(d), 3)]


def decode_bytes(data):
    """Read PNG or PPM bytes. The first bytes tell the type."""
    from . import pngio, pnm
    if data[:2] in (b"P6", b"P3"):
        return pnm.decode_pnm(data)
    return pngio.decode_png(data)


def load(path):
    return decode_bytes(Path(path).read_bytes())


def save(path, img):
    """Write PNG or PPM. The extension picks the type."""
    from . import pngio, pnm
    ext = Path(path).suffix.lower()
    if ext == ".png":
        data = pngio.encode_png(img)
    elif ext == ".ppm":
        data = pnm.encode_ppm(img)
    else:
        raise ValueError("output file must end in .png or .ppm")
    Path(path).write_bytes(data)
