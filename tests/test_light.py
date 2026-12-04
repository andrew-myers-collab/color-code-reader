import unittest

from color_code_reader import image, reader
from tests.helpers import SAMPLES, run_cli

WORLD = "HELLO, WORLD"


class LightToleranceTests(unittest.TestCase):
    def decode(self, name):
        return reader.analyze(image.load(SAMPLES / "light" / name))

    def test_gradient(self):
        a = self.decode("gradient.png")
        self.assertEqual(a.text, WORLD)
        self.assertIn("DEC011", [f.id for f in a.findings])

    def test_cast(self):
        self.assertEqual(self.decode("cast.png").text, WORLD)

    def test_offset(self):
        self.assertEqual(self.decode("offset.png").text, WORLD)

    def test_noise(self):
        self.assertEqual(self.decode("noise.png").text, WORLD)

    def test_scaled(self):
        self.assertEqual(self.decode("scaled.png").text, WORLD)

    def test_combined(self):
        a = self.decode("combined.png")
        self.assertEqual(a.text, WORLD)
        self.assertTrue(a.ok)

    def test_gradient_exit_zero_with_warning(self):
        code, out, _ = run_cli("decode", SAMPLES / "light/gradient.png")
        self.assertEqual(code, 0)
        self.assertIn("DEC011 warning", out)
        self.assertIn("text: HELLO, WORLD", out)

    def test_every_light_sample_decodes_clean_of_errors(self):
        for path in sorted((SAMPLES / "light").glob("*.png")):
            with self.subTest(path.name):
                self.assertTrue(reader.analyze(image.load(path)).ok)


if __name__ == "__main__":
    unittest.main()
