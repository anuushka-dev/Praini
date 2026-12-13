"""Create the PDF and the five Markdown figures from the recorded measurements."""
import csv
import json
import math
import os
import statistics
import subprocess
import tempfile
from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics as metrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

DOCS = Path(__file__).resolve().parent
ROOT = DOCS.parent
RESULT = json.loads((ROOT / "benchmarks/results.json").read_text(encoding="utf-8"))
DATA = RESULT["results"]
with (DOCS / "data/praini-revisions.csv").open(encoding="utf-8") as stream:
    HISTORY = list(csv.DictReader(stream))
FONT_DIR = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
for name, file in zip(("regular", "semibold", "bold", "mono", "boldmono"),
                      ("segoeui", "seguisb", "segoeuib", "consola", "consolab")):
    metrics.registerFont(TTFont(name, str(FONT_DIR / (file + ".ttf"))))

INK, TEAL, RUST, STEEL = "#122F36", "#00736B", "#B44420", "#476481"
MUTED, LINE, WASH, MINT = "#50666B", "#C9D8D8", "#F2F6F5", "#E0F3ED"
PAPER, MANGO, PEACH = "#FFFFFF", "#F9B768", "#FDEEE5"
WIDTH, HEIGHT = A4
W = 510
M = (WIDTH - W) / 2
NAMES = [("Praini", "Praini", TEAL), ("C-Oz", "C  -Oz", STEEL), ("C-O2", "C  -O2", RUST)]
SIFIVE = "https://www.scs.stanford.edu/~zyedidia/docs/sifive/sifive-fe310.pdf"
ISA = "https://docs.riscv.org/reference/isa/v20260120/unpriv/rv32.html"


def length(text, font, size):
    return metrics.stringWidth(text, font, size)


class Sheet:
    """All layout coordinates use points from the top left of the text area."""
    def __init__(self, page, x=0, y=0):
        self.c, self.x, self.y = page, x, y

    def at(self, y):
        return Sheet(self.c, self.x, self.y - y)

    def box(self, x, y, w, h, color, r=0):
        self.c.setFillColor(HexColor(color))
        self.c.roundRect(self.x + x, self.y - y - h, w, h, r, fill=1, stroke=0)

    def line(self, x1, y1, x2, y2, color=LINE, width=0.65):
        self.c.setStrokeColor(HexColor(color))
        self.c.setLineWidth(width)
        self.c.line(self.x+x1, self.y-y1, self.x+x2, self.y-y2)

    def dot(self, x, y, r=2, color=TEAL):
        self.c.setFillColor(HexColor(color))
        self.c.circle(self.x+x, self.y-y, r, fill=1, stroke=0)

    def arrow(self, x, y, x2, y2, color=TEAL):
        self.line(x, y, x2, y2, color, 1.3)
        angle = math.atan2(y2-y, x2-x)
        for a in (angle+0.53, angle-0.53):
            self.line(x2-5*math.cos(a), y2-5*math.sin(a), x2, y2, color, 1.3)

    def text(self, x, y, text, size=10.4, face="regular", color=INK, align="left", maximum=None):
        text = str(text)
        span = length(text, face, size)
        if maximum is not None and span > maximum + 0.15:
            raise ValueError(f"{text!r} needs {span:.1f} pt, have {maximum:.1f} pt")
        pos = x - {"right": span, "center": span/2, "left": 0}[align]
        if pos < -0.5 or pos + span > W + 0.5:
            raise ValueError(f"Overflow {pos:.1f}..{pos+span:.1f} on {text!r}")
        self.c.setFont(face, size)
        self.c.setFillColor(HexColor(color))
        self.c.drawString(self.x+pos, self.y-y, text)
        return span

    def label(self, x, y, text, color=TEAL):
        self.text(x, y, text, 8.7, "bold", color)

    def para(self, y, text, rows, x=0, width=W, size=11.1, leading=16, color=INK):
        lines, line = [], ""
        for word in text.split():
            check = (line + " " + word).strip()
            if length(check, "regular", size) > width:
                lines.append(line)
                line = word
            else:
                line = check
        lines.append(line)
        if len(lines) > rows:
            raise ValueError(f"Need {len(lines)} lines instead of {rows} for {text}")
        for i, line in enumerate(lines):
            self.text(x, y+i*leading, line, size, "regular", color, maximum=width)
        return y + len(lines)*leading

    def terminal(self, y, lines, size=10.6, leading=15.2):
        self.box(0, y, W, leading*len(lines)+18, INK, 5)
        for i, line in enumerate(lines):
            self.text(13, y+18+i*leading, line, size, "mono", PAPER, maximum=W-26)

    def title(self, y, text):
        self.text(0, y, text, 16, "bold")

    def link(self, x, y, text, url):
        w = self.text(x, y, text, 9.5, "semibold", TEAL)
        self.line(x, y+2.4, x+w, y+2.4, TEAL, 0.45)
        self.c.linkURL(url, (self.x+x, self.y-y-3, self.x+x+w, self.y-y+10), relative=0)


def waveform(g):
    d = DATA["Praini"]
    count = d["instructions"]
    steps = d["write_steps"][5:]
    assert len(steps) == 6
    g.box(0, 0, W, 151, WASH, 6)
    g.label(14, 19, "GPIO 5    /    OUTPUT TRACE")
    g.text(495, 19, "Simulated RV32I instructions", 9.3, "semibold", MUTED, "right")
    xs = lambda n: 57 + n * 430/count
    for y, level in [(52, "HIGH"), (97, "LOW")]:
        g.text(14, y+3, level, 9.5, "boldmono", MUTED)
        g.line(57, y, 487, y)
    for k in range(3):
        left, right = (xs(n) for n in steps[2*k:2*k+2])
        g.box(left, 52, right-left, 45, "#CCE9E1")
        g.text((left+right)/2, 77, f"{k+1}", 11, "bold", TEAL, "center")
    x, y = xs(0), 97
    for n in [0] + steps + [count]:
        xp = xs(n)
        g.line(xp, 39, xp, 107, LINE, 0.55)
        g.line(x, y, xp, y, TEAL, 2.2)
        if n in steps:
            y2 = 149-y
            g.line(xp, y, xp, y2, TEAL, 2.2)
            g.dot(xp, y2, 2.6, RUST)
            y = y2
        g.text(xp, 119, n, 9.4, "boldmono", INK, "center")
        x = xp
    g.text(57, 139, "Instruction number", 9, "semibold", MUTED)
    g.text(487, 139, "First idle jump", 9, "semibold", MUTED, "right")


def flow(g):
    g.box(0, 0, W, 241, WASH, 6)
    g.label(14, 18, "ONCE    /    BOOTSTRAP")
    g.text(14, 39, "Node.js reads the seed and Praini modules", 11.1, "semibold")
    g.arrow(248, 35, 278, 35)
    g.text(290, 39, "target/praini", 11.2, "boldmono", TEAL)
    g.text(496, 39, "Linux x86-64", 9.3, "regular", MUTED, "right")
    g.line(14, 54, 496, 54)
    g.label(14, 74, "EACH BUILD    /    NATIVE COMPILER")
    for x, top, sub in [(14, "Source file", "UTF-8 text"), (184, "Read tokens", "Keep line numbers"),
                        (354, "Choose target", "First keyword")]:
        g.box(x, 86, 142, 46, INK, 4)
        g.text(x+71, 104, top, 11.2, "bold", PAPER, "center")
        g.text(x+71, 119, sub, 9.3, "regular", "#C7DFDA", "center")
    for x in (156, 326):
        g.arrow(x+3, 109, x+25, 109)
    g.line(425, 132, 425, 148, TEAL, 1.25)
    g.line(126, 148, 425, 148, TEAL, 1.25)
    for x, center, head, mid, end, shade, color in [
        (14, 126, "yantra rv32i", "Raw image or linked ELF32", "Run in the GPIO simulator", MINT, TEAL),
        (270, 382, "Native core", "Linux x86-64 ELF", "Run or rebuild the compiler", PEACH, RUST),
    ]:
        g.arrow(center, 148, center, 161)
        g.box(x, 164, 226, 63, shade, 4)
        g.text(center+1, 180, head, 10.6, "boldmono", color, "center")
        g.text(center+1, 198, mid, 11.1, "semibold", INK, "center")
        g.text(center+1, 214, end, 9.7, "regular", MUTED, "center")


def memory(g):
    g.box(0, 0, W, 198, WASH, 6)
    g.label(14, 19, "LINKED.ELF    /    16 KiB OF TARGET MEMORY")
    g.text(496, 19, "Address gaps compressed", 9.3, "semibold", MUTED, "right")
    for x, name in [(14, "START"), (118, "BYTES"), (174, "OBJECT"), (332, "AFTER EXECUTION")]:
        g.label(x, 43, name, MUTED)
    for y, addr, count, label, val, color in [
        (52, "0x80000100", 280, "_start", "RV32I code", STEEL),
        (89, "0x80000800", 4, "samples[0]", "0x00000020", TEAL),
        (116, "0x80000804", 4, "samples[1]", "0x00000020", TEAL),
        (156, "0x80003ffc", 4, "cursor", "0x80000804", RUST)
    ]:
        g.box(11, y, 444, 26, PAPER, 2)
        g.box(11, y, 3, 26, color)
        for x, s, c in [(21, addr, INK), (119, count, MUTED), (174, label, color), (332, val, color)]:
            g.text(x, y+17, s, 10.5, "boldmono", c)
    g.line(419, 169, 474, 169, RUST, 1.3)
    g.line(474, 169, 474, 141, RUST, 1.3)
    g.line(474, 141, 247, 141, RUST, 1.3)
    g.arrow(247, 141, 247, 129, RUST)
    g.text(275, 154, "points to", 8.8, "semibold", RUST, "center")


def comparison(g):
    g.box(0, 0, W, 302, WASH, 6)
    g.label(14, 19, "01    BUILD TIME    /    MILLISECONDS")
    g.text(496, 19, "33 builds each    /    logarithmic axis", 9, "semibold", MUTED, "right")
    g.text(14, 37, "Dots show medians. Lines span the middle 50% of builds.", 9.5, "regular", MUTED)
    g.text(496, 37, "Median (ms)", 9.3, "semibold", MUTED, "right")
    xx = lambda t: 90 + 313*math.log(t/0.5)/math.log(200/0.5)
    for tick in (0.5, 1, 2, 5, 10, 20, 50, 100, 200):
        x = xx(tick)
        g.line(x, 49, x, 119)
        g.text(x, 133, tick, 8.9, "mono", MUTED, "center")
    for i, (k, label, color) in enumerate(NAMES):
        d = DATA[k]
        y = 59+25*i
        g.text(14, y+3, label, 10.6, "boldmono", color)
        g.line(90, y, 403, y, LINE, 0.45)
        a, m, b = (xx(d[key]) for key in ("q1_ms", "median_ms", "q3_ms"))
        g.line(a, y, b, y, color, 2.0)
        for x in (a, b):
            g.line(x, y-4.8, x, y+4.8, color, 1.15)
        g.dot(m, y, 3.15, color)
        g.text(496, y+3.6, f"{d['median_ms']:.3f}", 11.5, "boldmono", color, "right")
    g.line(14, 150, 496, 150)
    for x, key, top, limit in [(14, "image_bytes", "02    RAW IMAGE    /    BYTES", 256),
                                (265, "instructions", "03    EXECUTED    /    INSTRUCTIONS", 210)]:
        g.label(x, 171, top)
        for i, (k, label, color) in enumerate(NAMES):
            y = 194+25*i
            val = DATA[k][key]
            g.text(x, y+3, label, 10.2, "boldmono", color)
            g.box(x+55, y-5.6, 143, 11.2, "#DFE8E6")
            g.box(x+55, y-5.6, 143*val/limit, 11.2, color)
            g.text(x+231, y+3.6, val, 11.2, "boldmono", color, "right")
        for p, val in [(55, 0), (126.5, limit//2), (198, limit)]:
            g.text(x+p, 266, val, 8.8, "mono", MUTED, "center")
    g.line(14, 275, 496, 275)
    g.text(14, 292, "GPIO 5   /   Three pulses   /   RV32I   /   Praini and C with Clang + LLD 21.1.8   /   WSL2", 9.1, "semibold", MUTED)


def revisions(g):
    g.box(0, 0, W, 172, WASH, 6)
    g.label(14, 20, "MEDIAN BUILD TIME    /    MILLISECONDS")
    for i, (label, color) in enumerate([("Previous", STEEL), ("Current", TEAL)]):
        g.box(352+79*i, 12, 9, 9, color)
        g.text(366+79*i, 20, label, 9, "semibold", MUTED)
    for tick in (0, 0.5, 1, 1.5, 2):
        x = 134 + tick*143
        g.line(x, 34, x, 143)
        g.text(x, 158, str(tick), 9, "mono", MUTED, "center")
    for i, d in enumerate(HISTORY):
        color = STEEL if d["revision"] == "Previous" else TEAL
        y = 48 + 57*(i//2) + (i%2)*21
        if i%2 == 0:
            g.text(14, y+8, d["workload"], 10.8, "semibold")
            g.text(14, y+23, d["builds"]+" builds each", 9.2, "regular", MUTED)
        g.box(134, y-6.5, float(d["median_ms"])*143, 13, color)
        g.text(496, y+3.8, d["median_ms"], 11.2, "boldmono", color, "right")


FIGURES = {"gpio-trace": (waveform, 151), "compiler-flow": (flow, 241), "memory-map": (memory, 198),
           "compiler-comparison": (comparison, 302), "praini-revisions": (revisions, 172)}


def export_figures():
    tmp = ROOT / "tmp/pdfs"
    tmp.mkdir(exist_ok=True, parents=True)
    out = DOCS / "figures"
    out.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=tmp) as folder:
        for name, (fn, h) in FIGURES.items():
            path = Path(folder) / (name+".pdf")
            c = Canvas(str(path), pagesize=(W+12, h+12), invariant=True)
            fn(Sheet(c, 6, h+6))
            c.save()
            subprocess.run(["pdftoppm", "-singlefile", "-r", "216", "-png",
                            str(path), str(out/name)], check=True)


def check_data():
    assert len(DATA) == 3
    for v in DATA.values():
        assert len(v["samples_ms"]) == 33
        assert math.isclose(statistics.median(v["samples_ms"]), v["median_ms"], abs_tol=1e-6)
        assert v["fences"] == v["writes"] == 11
    assert all(row["compiler_sha256"] == RESULT["input_sha256"]["praini"]
               for row in HISTORY if row["revision"] == "Current")
    assert [(v["image_bytes"], v["instructions"]) for v in DATA.values()] == [
        (156, 179), (180, 202), (256, 172)]
    assert [round(v["median_ms"], 3) for v in DATA.values()] == [0.795, 100.921, 103.128]
