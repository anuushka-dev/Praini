"""Exercise the Pico 2 serial protocol without importing pyserial or opening hardware."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from hardware.pico2 import capture


PROGRAM = b"test pulse program"
SHA = hashlib.sha256(PROGRAM).hexdigest()
BOARD = "A00123456789abcd"
VALID = "PRAINI {nonce} " + SHA + " " + BOARD + " 1521037 0101010\n"


class FakePort:
    def __init__(self, reply=VALID):
        self.reply = reply
        self.opens = 0
        self.closed = False
        self.pending = b"stale response\n"
        self.requests = []

    def __call__(self, **options):
        self.opens += 1
        self.options = options
        self.timeout = options["timeout"]
        return self

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.closed = True

    def reset_input_buffer(self):
        self.pending = b""

    def write(self, data):
        self.requests.append(data)
        match = re.fullmatch(rb"PRAINI ([a-f0-9]{16})\n", data)
        if not match:
            raise AssertionError("Unexpected serial data")
        self.pending += self.reply.replace("{nonce}", match[1].decode()).encode("ascii")
        return len(data)

    def read(self, count):
        data, self.pending = self.pending[:count], self.pending[count:]
        return data


class CaptureTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.binary = self.root / "pulse.bin"
        self.binary.write_bytes(PROGRAM)

    def check_reply(self, reply, **kw):
        device = FakePort(reply)
        path, report = capture.capture("COM6", self.binary, serial_factory=device, **kw)
        self.assertEqual(json.loads(path.read_text(encoding="utf-8")), report)
        self.assertEqual(device.options["port"], "COM6")
        self.assertEqual(device.options["baudrate"], 115200)
        self.assertEqual(device.requests, [f"PRAINI {report['challenge']}\n".encode()])
        self.assertTrue(device.closed)
        return path, report

    def test_fresh_session(self):
        with patch.object(capture, "OUTPUT_DIR", self.root):
            a, first = self.check_reply(VALID)
            b, second = self.check_reply(VALID.replace("1521037", "1").replace("\n", "\r\n"))
        self.assertNotEqual(a, b)
        self.assertNotEqual(first["challenge"], second["challenge"])
        self.assertEqual(first["response"]["board_id"], BOARD)
        self.assertEqual(first["response"]["payload_sha256"], SHA)
        self.assertEqual(first["response"]["elapsed_us"], 1521037)
        self.assertEqual(first["response"]["samples"], "0101010")
        self.assertEqual(datetime.fromisoformat(first["time_utc"]).tzinfo, timezone.utc)
        self.assertTrue(first["passed"] and second["passed"])
        self.assertTrue(all(first["checks"].values()))

    def test_wrong_board_response(self):
        for key, reply in [
            ("challenge", VALID.replace("{nonce}", "0"*16)),
            ("payload_sha256", VALID.replace(SHA, "0"*64)),
            ("gpio3", VALID.replace("0101010", "0000000")),
        ]:
            with self.subTest(key=key):
                _, report = self.check_reply(reply, output=self.root / (key + ".json"))
                self.assertFalse(report["passed"])
                self.assertFalse(report["checks"][key])
                self.assertTrue(report["checks"]["format"])
                self.assertIn(key, report["error"])

    def test_malformed_response(self):
        for i, reply in enumerate([
            VALID.replace("1521037", "-1"), VALID.replace("1521037", "1.2"),
            VALID.replace(BOARD, "123"), VALID.replace(SHA, SHA.upper()),
            VALID.replace("0101010", "010"), VALID.replace("0101010", "010101X"),
            VALID.replace("PRAINI", "OTHER"), VALID.replace("\n", " extra\n"), "a"*300,
        ]):
            with self.subTest(i=i):
                _, report = self.check_reply(reply, output=self.root / f"bad{i}.json")
                self.assertFalse(report["passed"] or report["checks"]["format"])
                self.assertIsNone(report["response"])

    def test_deadline(self):
        for i, reply in enumerate(["", VALID.rstrip(), VALID]):
            # The final case never pauses between bytes, but delivery is too slow.
            ticks = iter(range(500))
            increment = 0.01 if i == 2 else 0.001
            with patch.object(capture.time, "monotonic", side_effect=lambda: next(ticks)*increment):
                _, report = self.check_reply(reply, output=self.root / f"late{i}.json", timeout=0.4)
            self.assertFalse(report["passed"])
            self.assertIn("Timed out", report["error"])

    def test_refuse_before_opening_port(self):
        device = FakePort()
        dest = self.root / "existing.json"
        dest.write_bytes(b"old record")
        with self.assertRaises(FileExistsError):
            capture.capture("COM6", self.binary, dest, serial_factory=device)
        self.assertEqual(dest.read_bytes(), b"old record")
        with self.assertRaises(FileNotFoundError):
            capture.capture("COM6", self.root / "missing", serial_factory=device)
        with self.assertRaises(ValueError):
            capture.capture("", self.binary, serial_factory=device)
        for seconds in (0, -1, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                capture.capture("COM6", self.binary, timeout=seconds, serial_factory=device)
        self.assertEqual(device.opens, 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
