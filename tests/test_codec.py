import unittest

from color_code_reader import checks, codec

HELLO = [0, 0, 0, 0, 2, 5, 1, 0, 2, 1, 2, 4, 6, 1, 1, 4, 2, 3, 7, 4,
         0, 5, 0, 4, 3, 1, 0, 3, 3, 0]


class CodecTests(unittest.TestCase):
    def test_hello_symbols(self):
        self.assertEqual(codec.text_symbols("HELLO"), HELLO)

    def test_hello_crc(self):
        import zlib
        self.assertEqual(zlib.crc32(b"HELLO") & 0xFFFFFFFF, 0xC1446436)

    def test_hello_layout(self):
        roles = codec.layout(30)
        self.assertEqual(len(roles), 40)
        self.assertEqual([i for i, r in enumerate(roles) if r == "REF"], [4, 13, 22, 31])
        self.assertEqual(roles[:4], ["SYNC"] * 4)
        self.assertEqual(roles[38:], ["END", "END"])
        self.assertEqual(codec.patch_count(30), 40)

    def test_hello_strip_symbols(self):
        strip = codec.strip_symbols(HELLO)
        self.assertEqual(strip[:5], [7, 0, 7, 0, 7])
        self.assertEqual(strip[5:13], HELLO[:8])
        self.assertEqual(strip[13], 7)
        self.assertEqual(strip[32:38], HELLO[24:])
        self.assertEqual(strip[38:], [0, 7])

    def test_empty_text(self):
        syms = codec.text_symbols("")
        self.assertEqual(len(syms), 16)  # 48 bits
        frame = codec.unframe(syms)
        self.assertEqual((frame.status, frame.payload), ("ok", b""))

    def test_size_limit(self):
        self.assertEqual(codec.unframe(codec.text_symbols("a" * 1024)).status, "ok")
        with self.assertRaises(checks.CheckError) as ctx:
            codec.text_symbols("a" * 1025)
        self.assertEqual(ctx.exception.finding.id, "ENC001")

    def test_limit_counts_bytes_not_characters(self):
        with self.assertRaises(checks.CheckError):
            codec.text_symbols("é" * 513)  # 1026 bytes

    def test_multibyte_utf8(self):
        text = "Café ✓ \U0001F600"
        frame = codec.unframe(codec.text_symbols(text))
        self.assertEqual(frame.payload.decode("utf-8"), text)

    def test_padding_bits_zero(self):
        # HELLO: 88 bits, 2 padding bits. They are the last 2 bits of the last symbol.
        self.assertEqual(HELLO[-1] & 3, 0)
        for text in ("a", "ab", "abc", "abcd"):
            syms = codec.text_symbols(text)
            bits = "".join(format(s, "03b") for s in syms)
            used = 48 + 8 * len(text)
            self.assertEqual(bits[used:], "0" * (len(bits) - used))

    def test_layout_inverse(self):
        for n in range(7, 201):
            d = codec.data_count(n)
            if d is None:
                self.assertFalse(any(codec.patch_count(k) == n for k in range(1, 200)), n)
            else:
                self.assertEqual(codec.patch_count(d), n)
                self.assertEqual(len(codec.layout(d)), n)

    def test_unframe_length_mismatch(self):
        syms = codec.text_symbols("HELLO")
        self.assertEqual(codec.unframe(syms + [0, 0]).status, "length")

    def test_unframe_crc_mismatch(self):
        syms = list(codec.text_symbols("HELLO"))
        syms[12] ^= 1
        self.assertEqual(codec.unframe(syms).status, "crc")


if __name__ == "__main__":
    unittest.main()
