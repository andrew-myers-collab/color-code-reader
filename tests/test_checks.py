import unittest

from color_code_reader import degrade, image, reader, render
from tests.helpers import SAMPLES, run_cli


def ids(a):
    return [f.id for f in a.findings]


def analyze(rel):
    return reader.analyze(image.load(SAMPLES / rel))


class CheckTests(unittest.TestCase):
    def test_dec001_not_png(self):
        code, out, _ = run_cli("decode", SAMPLES / "defects/notpng.png")
        self.assertEqual(code, 1)
        self.assertIn("DEC001 error", out)

    def test_dec001_bad_chunk(self):
        code, out, _ = run_cli("decode", SAMPLES / "defects/badchunk.png")
        self.assertEqual(code, 1)
        self.assertIn("DEC001 error", out)

    def test_dec002_dark(self):
        self.assertEqual(ids(analyze("defects/dark.png")), ["DEC002"])

    def test_dec003_width_not_multiple(self):
        img = render.render_text("HELLO, WORLD", 16).crop_columns(0, 40 * 16 + 8)
        self.assertEqual(ids(reader.analyze(img)), ["DEC003"])

    def test_dec003_invalid_patch_count(self):
        img = render.render_text("HELLO, WORLD", 16).crop_columns(0, 34 * 16)  # M = 28
        self.assertEqual(ids(reader.analyze(img)), ["DEC003"])

    def test_dec004_reference_too_dark(self):
        img = degrade.degrade(render.render_text("HELLO", 16), gain_from=1.0, gain_to=0.05)
        self.assertIn("DEC004", ids(reader.analyze(img)))

    def test_dec005_truncated(self):
        a = analyze("defects/truncated.png")
        self.assertEqual(a.n, 33)
        self.assertIn("DEC005", ids(a))
        self.assertIsNone(a.text)

    def test_dec006_flip(self):
        a = analyze("defects/flip.png")
        self.assertEqual(ids(a), ["DEC006"])
        self.assertEqual(a.checksum, "fail")
        self.assertIsNone(a.text)

    def test_dec007_bad_utf8(self):
        a = analyze("defects/badutf8.png")
        self.assertEqual(ids(a), ["DEC007"])
        self.assertEqual(a.checksum, "ok")

    def test_dec010_lowconf_exit_zero(self):
        a = analyze("defects/lowconf.png")
        self.assertEqual(ids(a), ["DEC010"])
        self.assertEqual(a.findings[0].patch, 18)
        self.assertEqual(a.text, "HELLO")
        code, _, _ = run_cli("decode", SAMPLES / "defects/lowconf.png")
        self.assertEqual(code, 0)

    def test_error_samples_exit_one(self):
        for name in ("badchunk", "badutf8", "dark", "flip", "notpng", "truncated"):
            with self.subTest(name):
                code, _, _ = run_cli("decode", SAMPLES / "defects" / (name + ".png"))
                self.assertEqual(code, 1)


class DegradeTests(unittest.TestCase):
    def test_default_is_identity(self):
        img = render.render_text("HELLO", 16)
        self.assertEqual(degrade.degrade(img).pixels(), img.pixels())

    def test_noise_is_repeatable(self):
        img = render.render_text("HELLO", 8)
        a = degrade.degrade(img, noise=10, seed=5)
        b = degrade.degrade(img, noise=10, seed=5)
        c = degrade.degrade(img, noise=10, seed=6)
        self.assertEqual(a.pixels(), b.pixels())
        self.assertNotEqual(a.pixels(), c.pixels())

    def test_gain_and_clamp(self):
        img = image.Image(2, 1, bytes([200, 100, 0, 200, 100, 0]))
        out = degrade.degrade(img, gain_from=2.0, gain_to=2.0, offset=-50)
        self.assertEqual(out.pixels(), [(255, 150, 0), (255, 150, 0)])

    def test_scale_size(self):
        out = degrade.degrade(render.render_text("HELLO", 16), scale=1.5)
        self.assertEqual((out.width, out.height), (960, 24))


if __name__ == "__main__":
    unittest.main()
