"""Offline Pico 2 UF2 checks. Run with python -B tests/pico2_uf2.py."""
from pathlib import Path
import struct
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "hardware/pico2"))
from verify_uf2 import verify_uf2

BASE = 0x20000000
PAYLOAD = bytes.fromhex("93021000 13033000 b3826200 6f000000")


def sample(linked=False):
    # The SDK places this block after startup code. The payload straddles two pages.
    data = bytearray(512)
    struct.pack_into("<10I", data, 64, 0xFFFFDED3, 0x11010142, 0x344, BASE + 128,
                     0x20082000, 0x203, BASE, 0x6FF, 256 if linked else 0, 0xAB123579)
    if linked:
        struct.pack_into("<IIIiI", data, 320, 0xFFFFDED3, 0x1FE, 0x1FF, -256, 0xAB123579)
    data[248:264] = PAYLOAD
    return b"".join(struct.pack("<8I256s220xI", 0x0A324655, 0x9E5D5157, 0x2000,
                                BASE + 256 * i, 256, i, 2, 0xE48BFF5A,
                                data[256 * i:256 * (i + 1)], 0x0AB16F30)
                    for i in range(2))


def change(image, offset, value):
    return image[:offset] + struct.pack("<I", value) + image[offset + 4:]


class PicoUF2(unittest.TestCase):
    def test_sdk_layout_and_shuffled_records(self):
        for linked in (False, True):
            image = sample(linked)
            verify_uf2(image, PAYLOAD)
            verify_uf2(image[512:] + image[:512], PAYLOAD)

    def test_bad_headers_in_either_sector(self):
        image = sample()
        for offset, value in ((0, 0), (4, 0), (508, 0), (8, 0), (8, 0x2001),
                              (8, 0xA000), (12, 0x10000000), (12, 0x20082000),
                              (12, BASE + 1), (16, 128), (20, 2), (24, 1), (28, 0xE48BFF59)):
            for sector in (0, 512):
                with self.subTest(sector=sector, offset=offset, value=value):
                    with self.assertRaises(ValueError):
                        verify_uf2(change(image, sector + offset, value), PAYLOAD)

    def test_missing_duplicate_and_discontinuous_pages(self):
        image = sample()
        for bad in (b"", image[:-1], image[:512], image + image[:512],
                    change(image, 512 + 20, 0), change(image, 512 + 12, BASE),
                    change(image, 512 + 12, BASE + 512)):
            with self.assertRaises(ValueError):
                verify_uf2(bad, PAYLOAD)

    def test_bad_image_definition(self):
        image = sample()
        for word, value in ((0, 0), (1, 0x10210142), (1, 0x11020142), (2, 0x44),
                            (2, 0xFF44), (2, 0x3FE), (3, BASE + 1), (3, BASE + 64), (3, BASE + 512),
                            (4, 0x10000000), (6, 0), (7, 0x4FF), (8, 3), (8, 512), (9, 0)):
            with self.subTest(word=word, value=value):
                with self.assertRaises(ValueError):
                    verify_uf2(change(image, 32 + 64 + 4 * word, value), PAYLOAD)
        with self.assertRaises(ValueError):
            verify_uf2(change(sample(True), 512 + 32 + 64 + 12, 0), PAYLOAD)
        with self.assertRaises(ValueError):
            verify_uf2(change(sample(True), 32 + 64 + 12, BASE + 320), PAYLOAD)

    def test_payload_must_match_once_in_loaded_bytes(self):
        image = sample()
        for bad in (b"", PAYLOAD[::-1], PAYLOAD[:-1] + b"j"):
            with self.assertRaises(ValueError):
                verify_uf2(image, bad)
        with self.assertRaises(ValueError):
            verify_uf2(image[:160] + PAYLOAD + image[176:], PAYLOAD)
        # Header and sector padding bytes never enter SRAM.
        with self.assertRaises(ValueError):
            verify_uf2(image[:300] + b"padding" + image[307:], b"padding")


if __name__ == "__main__":
    unittest.main()
