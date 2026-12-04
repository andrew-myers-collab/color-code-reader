import tempfile
import unittest
from pathlib import Path

from color_code_reader import image, pngio, pnm
from color_code_reader.image import Image, ImageError
from tests.helpers import chunk, png_from_raw, SIG

# Two rows, two RGB pixels each. Known true pixels:
ROW0 = bytes([10, 20, 30, 40, 50, 60])
ROW1 = bytes([15, 25, 35, 100, 90, 80])


def sub(row, bpp=3):
    return bytes((row[i] - (row[i - bpp] if i >= bpp else 0)) & 255 for i in range(len(row)))


def up(row, prev):
    return bytes((row[i] - prev[i]) & 255 for i in range(len(row)))


def avg(row, prev, bpp=3):
    return bytes((row[i] - (((row[i - bpp] if i >= bpp else 0) + prev[i]) >> 1)) & 255
                 for i in range(len(row)))


def paeth(row, prev, bpp=3):
    out = []
    for i in range(len(row)):
        a = row[i - bpp] if i >= bpp else 0
        b = prev[i]
        c = prev[i - bpp] if i >= bpp else 0
        out.append((row[i] - pngio._paeth(a, b, c)) & 255)
    return bytes(out)


class ImageIoTests(unittest.TestCase):
    def check_rows(self, row0_filtered, ft0, row1_filtered, ft1):
        raw = bytes([ft0]) + row0_filtered + bytes([ft1]) + row1_filtered
        img = pngio.decode_png(png_from_raw(2, 2, raw))
        self.assertEqual(bytes(img.data), ROW0 + ROW1)

    def test_png_round_trip(self):
        img = Image(3, 2, bytes(range(18)))
        back = pngio.decode_png(pngio.encode_png(img))
        self.assertEqual((back.width, back.height), (3, 2))
        self.assertEqual(back.pixels(), img.pixels())

    def test_filter_none(self):
        self.check_rows(ROW0, 0, ROW1, 0)

    def test_filter_sub(self):
        self.check_rows(sub(ROW0), 1, sub(ROW1), 1)

    def test_filter_up(self):
        self.check_rows(ROW0, 0, up(ROW1, ROW0), 2)

    def test_filter_average(self):
        self.check_rows(avg(ROW0, bytes(6)), 3, avg(ROW1, ROW0), 3)

    def test_filter_paeth(self):
        self.check_rows(paeth(ROW0, bytes(6)), 4, paeth(ROW1, ROW0), 4)

    def test_rgba_drops_alpha(self):
        raw = b"\x00" + bytes([1, 2, 3, 255, 4, 5, 6, 0])
        img = pngio.decode_png(png_from_raw(2, 1, raw, ctype=6))
        self.assertEqual(bytes(img.data), bytes([1, 2, 3, 4, 5, 6]))

    def test_bad_signature(self):
        with self.assertRaises(ImageError):
            pngio.decode_png(b"NOTAPNG!" + bytes(30))

    def test_bad_chunk_crc(self):
        data = bytearray(pngio.encode_png(Image(2, 2, bytes(12))))
        at = data.index(b"IDAT")
        (length,) = __import__("struct").unpack(">I", data[at - 4:at])
        data[at + 4 + length] ^= 0xFF
        with self.assertRaisesRegex(ImageError, "CRC"):
            pngio.decode_png(bytes(data))

    def test_16_bit_rejected(self):
        with self.assertRaisesRegex(ImageError, "8-bit"):
            pngio.decode_png(png_from_raw(1, 1, bytes(7), depth=16))

    def test_interlace_rejected(self):
        with self.assertRaisesRegex(ImageError, "interlaced"):
            pngio.decode_png(png_from_raw(1, 1, bytes(4), interlace=1))

    def test_gray_rejected(self):
        with self.assertRaisesRegex(ImageError, "RGB"):
            pngio.decode_png(png_from_raw(1, 1, bytes(2), ctype=0))

    def test_ancillary_chunk_skipped(self):
        data = pngio.encode_png(Image(2, 1, bytes([9, 8, 7, 6, 5, 4])))
        at = data.index(b"IDAT") - 4
        data = data[:at] + chunk(b"tEXt", b"note\x00hi") + data[at:]
        self.assertEqual(bytes(pngio.decode_png(data).data), bytes([9, 8, 7, 6, 5, 4]))

    def test_ppm_p6_round_trip(self):
        img = Image(2, 2, bytes(range(12)))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.ppm"
            image.save(path, img)
            back = image.load(path)
        self.assertEqual(back.pixels(), img.pixels())

    def test_ppm_p3_comments_and_maxval(self):
        text = b"P3\n# a comment\n2 1 # size\n15\n0 15 7\n15 0 # mid\n15\n"
        img = pnm.decode_pnm(text)
        self.assertEqual(bytes(img.data), bytes([0, 255, 119, 255, 0, 255]))

    def test_ppm_bad_header(self):
        with self.assertRaises(ImageError):
            pnm.decode_pnm(b"P6\n2 x\n255\n")

    def test_save_rejects_other_extension(self):
        with self.assertRaises(ValueError):
            image.save("x.jpg", Image(1, 1, bytes(3)))


if __name__ == "__main__":
    unittest.main()
