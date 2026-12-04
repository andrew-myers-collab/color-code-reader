import unittest

from color_code_reader import image, reader, render
from tests.helpers import SAMPLES, run_cli


def read_sample(rel):
    return reader.analyze(image.load(SAMPLES / rel))


class ReaderTests(unittest.TestCase):
    def test_clean_samples_decode(self):
        for rel, text in (("clean/hello.png", "HELLO"), ("clean/hello.ppm", "HELLO"),
                          ("clean/unicode.png", "Room 4B - Café ✓")):
            with self.subTest(rel):
                a = read_sample(rel)
                self.assertEqual(a.text, text)
                self.assertEqual(a.checksum, "ok")
                self.assertEqual(a.findings, [])

    def test_patch_width_at_other_sizes(self):
        for px in (4, 12, 16):
            with self.subTest(px=px):
                a = reader.analyze(render.render_text("HELLO", px))
                self.assertEqual(a.text, "HELLO")
                self.assertEqual(a.patch_width, float(px))
                self.assertEqual(a.n, 40)

    def test_scaled_patch_width(self):
        a = read_sample("light/scaled.png")
        self.assertEqual(a.patch_width, 24.0)

    def test_sampling_ignores_patch_edges(self):
        img = render.render_text("HELLO", 16)
        for i in range(5, 38):  # leave the sync and the first reference alone
            for x in list(range(i * 16, i * 16 + 3)) + list(range(i * 16 + 13, i * 16 + 16)):
                for y in range(16):
                    img.set(x, y, (255, 0, 0))
        a = reader.analyze(img)
        self.assertEqual(a.text, "HELLO")

    def test_interpolation_between_references(self):
        pts = [(10.0, 200.0), (30.0, 100.0)]
        self.assertEqual(reader.interp(pts, 20.0), 150.0)
        self.assertEqual(reader.interp(pts, 25.0), 125.0)

    def test_interpolation_clamps_outside_range(self):
        pts = [(10.0, 200.0), (30.0, 100.0)]
        self.assertEqual(reader.interp(pts, 0.0), 200.0)
        self.assertEqual(reader.interp(pts, 99.0), 100.0)

    def test_margin_of_known_patch(self):
        a = read_sample("defects/lowconf.png")
        weak = [p for p in a.patches if p.index == 18][0]
        self.assertAlmostEqual(weak.margin, abs(100 / 255 - 0.5), places=6)
        strong = [p for p in a.patches if p.index == 5][0]
        self.assertAlmostEqual(strong.margin, 0.5, places=6)

    def test_inspect_roles(self):
        code, out, _ = run_cli("inspect", SAMPLES / "clean/hello.png")
        self.assertEqual(code, 0)
        lines = out.splitlines()
        self.assertEqual(len(lines), 40)
        roles = [ln.split()[1] for ln in lines]
        self.assertEqual(roles[:4], ["SYNC"] * 4)
        self.assertEqual(roles[4], "REF")
        self.assertEqual(roles[5], "DATA")
        self.assertEqual(roles[-2:], ["END", "END"])
        self.assertEqual(roles.count("DATA"), 30)
        self.assertEqual(len(lines[5].split()), 7)

    def test_white_ratio_clean_is_one(self):
        self.assertAlmostEqual(read_sample("clean/hello.png").white_ratio, 1.0)


if __name__ == "__main__":
    unittest.main()
