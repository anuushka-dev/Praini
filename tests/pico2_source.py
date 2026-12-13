"""Native Pico 2 test profile. Run after node native/build.mjs --pico2 on Linux."""
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SRC = (ROOT / "examples/pico2.prain").read_text(encoding="utf8")


class BoardSource(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.work = Path(temp.name)
        cls.cc = cls.work / "praini-pico2"
        subprocess.run([ROOT/"target/praini", ROOT/"target/praini-pico2.prain", "-o", cls.cc], check=True)

    def compile(self, source, ok=True):
        with tempfile.TemporaryDirectory(dir=self.work) as folder:
            src, binary = Path(folder)/"test.prain", Path(folder)/"program.bin"
            src.write_text(source, encoding="utf8")
            result = subprocess.run([self.cc, src, "-o", binary], capture_output=True, timeout=5)
            if not ok:
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(b"line", result.stderr)
                self.assertFalse(binary.exists())
                return
            self.assertEqual(result.returncode, 0, result.stderr)
            return binary.read_bytes()

    def test_languages(self):
        expected = (ROOT/"output/pico2/pulse.bin").read_bytes()
        self.assertEqual(self.compile(SRC), expected)
        self.assertEqual(self.compile("""यन्त्र pico2।
निर्गम कर्म २।
आवर्तय कर्म ३ {
    उच्च कर्म २। प्रतीक्षा कर्म २५० ms।
    नीच कर्म २। प्रतीक्षा कर्म २५० ms।
}"""), expected)
        self.assertNotEqual(self.compile(SRC.replace("250 ms", "375 ms", 1)), expected)

    def test_invalid_programs(self):
        for before, after in (("pico2;", "rv32i;"), ("karma 2;", "karma 3;"), ("karma 3 {", "karma 4 {"),
                              ("250 ms", "19 ms"), ("250 ms", "1001 ms"), ("250 ms", "250"),
                              ("uccha karma", "nicha karma"), ("nicha karma", "uccha karma"),
                              ("}", "} uccha karma 2;")):
            with self.subTest(replacement=after):
                self.compile(SRC.replace(before, after, 1), ok=False)


if __name__ == "__main__":
    unittest.main(verbosity=2)
