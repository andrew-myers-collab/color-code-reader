import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from color_code_reader import image
from tests.helpers import ROOT, SAMPLES, run_cli


class CliTests(unittest.TestCase):
    def test_speak_prints_only_text(self):
        code, out, _ = run_cli("decode", SAMPLES / "clean/hello.png", "--speak")
        self.assertEqual((code, out), (0, "HELLO\n"))

    def test_speak_failure_sentence(self):
        code, out, _ = run_cli("decode", SAMPLES / "defects/flip.png", "--speak")
        self.assertEqual(code, 1)
        self.assertEqual(out, "Could not read the code: the checksum does not match.\n")

    def test_json_keys(self):
        code, out, _ = run_cli("decode", SAMPLES / "clean/hello.png", "--format", "json")
        data = json.loads(out)
        self.assertEqual(code, 0)
        self.assertEqual(sorted(data), sorted(
            ["text", "ok", "patches", "patch_width", "symbols", "checksum",
             "white_ratio", "findings"]))
        self.assertEqual((data["text"], data["patches"], data["symbols"]), ("HELLO", 40, 30))
        code, out, _ = run_cli("decode", SAMPLES / "light/gradient.png", "--format", "json")
        finding = json.loads(out)["findings"][0]
        self.assertEqual(sorted(finding), ["id", "message", "patch", "severity"])

    def test_missing_file_exit_two(self):
        code, _, err = run_cli("decode", SAMPLES / "nope.png")
        self.assertEqual(code, 2)
        self.assertIn("error:", err)

    def test_usage_error_exit_two(self):
        self.assertEqual(run_cli("encode", "--out", "x.png")[0], 2)
        self.assertEqual(run_cli("encode", "HI", "--out", "x.png", "--patch", "3")[0], 2)
        self.assertEqual(run_cli("bogus")[0], 2)

    def test_encode_decode_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name in ("a.png", "a.ppm"):
                out = Path(tmp) / name
                self.assertEqual(run_cli("encode", "Shelf 12 ✓", "--out", out)[0], 0)
                code, text, _ = run_cli("decode", out, "--speak")
                self.assertEqual((code, text), (0, "Shelf 12 ✓\n"))

    def test_encode_from_file_strips_final_newline(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "in.txt"
            src.write_bytes(b"Room 4B\n")
            out = Path(tmp) / "o.png"
            self.assertEqual(run_cli("encode", "--in", src, "--out", out, "--patch", 8)[0], 0)
            self.assertEqual(run_cli("decode", out, "--speak")[1], "Room 4B\n")

    def test_encode_too_long_exit_one(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, _, err = run_cli("encode", "a" * 1025, "--out", Path(tmp) / "o.png")
            self.assertEqual(code, 1)
            self.assertIn("ENC001", err)

    def test_degrade_command(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "d.png"
            code, _, _ = run_cli("degrade", SAMPLES / "clean/hello.png", "--out", out,
                                 "--gain-from", "1.0", "--gain-to", "0.5",
                                 "--cast", "1,0.9,0.8", "--noise", "5", "--seed", "2")
            self.assertEqual(code, 0)
            self.assertEqual(run_cli("decode", out, "--speak")[1], "HELLO\n")
            self.assertEqual(run_cli("degrade", SAMPLES / "clean/hello.png", "--out", out,
                                     "--cast", "1,2")[0], 2)

    def test_text_mode_has_no_ansi_codes(self):
        for rel in ("clean/hello.png", "light/gradient.png", "defects/flip.png"):
            _, out, _ = run_cli("decode", SAMPLES / rel)
            self.assertNotIn("\x1b", out)

    def test_text_mode_layout(self):
        _, out, _ = run_cli("decode", SAMPLES / "clean/hello.png")
        self.assertEqual(out.splitlines(), [
            "text: HELLO",
            "patches: 40, patch width: 16.0 px, data symbols: 30, checksum: ok",
            "light: white ratio 1.00, low-confidence patches: 0"])

    def test_demo(self):
        code, out, _ = run_cli("demo")
        self.assertEqual(code, 0)
        self.assertEqual(len(out.splitlines()), 10)
        self.assertTrue(out.endswith("9 of 9 read\n"))

    def test_module_entry_point(self):
        done = subprocess.run(
            [sys.executable, "-m", "color_code_reader", "decode",
             str(SAMPLES / "clean/hello.png"), "--speak"],
            cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual((done.returncode, done.stdout), (0, "HELLO\n"))

    def test_generated_samples_match_committed(self):
        spec = importlib.util.spec_from_file_location("gen_samples", ROOT / "tools/gen_samples.py")
        gen = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(gen)
        with tempfile.TemporaryDirectory() as tmp:
            gen.generate(tmp)
            for path in sorted(SAMPLES.rglob("*.png")):
                if path.name == "notpng.png":
                    continue
                other = Path(tmp) / path.relative_to(SAMPLES)
                with self.subTest(path.name):
                    try:
                        old = image.load(path)
                    except image.ImageError:
                        self.assertEqual(path.read_bytes()[:20], other.read_bytes()[:20])
                        continue
                    new = image.load(other)
                    self.assertEqual((old.width, old.height), (new.width, new.height))
                    self.assertEqual(old.pixels(), new.pixels())


if __name__ == "__main__":
    unittest.main()
