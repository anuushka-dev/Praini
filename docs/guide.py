"""Print layout for Praini's six-page illustrated guide. Run from this directory or the root."""
from reportlab.pdfgen.canvas import Canvas

from render import (
    A4, HEIGHT, INK, LINE, M, MANGO, MUTED, PAPER, ROOT, SIFIVE, TEAL, W, WASH,
    ISA, Sheet, check_data, comparison, export_figures, flow, memory, revisions, waveform,
)


def page(c, number, category, title):
    g = Sheet(c, M, HEIGHT)
    c.bookmarkPage(f"page{number}")
    c.addOutlineEntry(title, f"page{number}")
    # A miniature three-pulse mark repeats across the running heads.
    for i in range(3):
        x = 1 + i*10
        g.line(x, 44, x, 34, TEAL, 1.75)
        g.line(x, 34, x+5, 34, TEAL, 1.75)
        g.line(x+5, 34, x+5, 44, TEAL, 1.75)
        g.line(x+5, 44, x+10, 44, TEAL, 1.75)
    g.text(41, 44, "Praini", 15, "bold")
    g.text(W, 43, f"{number:02d}    /    {category}", 9, "bold", TEAL, "right")
    g.line(0, 58, W, 58, LINE, 0.8)
    g.text(0, 101, title, 29, "bold")
    g.line(0, 789, W, 789)
    g.text(0, 807, "PRAINI     /     COMPILER GUIDE", 8.4, "bold", MUTED)
    g.text(W/2, 807, "13 DEC 2026", 8.4, "semibold", MUTED, "center")
    g.text(W, 807, f"{number:02d}     /     06", 9.4, "boldmono", TEAL, "right")
    return g


def start(c):
    g = page(c, 1, "QUICK START", "Three pulses in Praini")
    g.para(131, "Type Sanskrit-inspired commands with an English keyboard. This program switches a virtual pin on and off three times. GPIO means general-purpose input/output.", 2, size=12.3, leading=18)
    g.label(0, 184, "01    /    READ THE PROGRAM")
    g.text(W, 184, "examples/gpio.prain", 10, "mono", MUTED, "right")
    g.box(0, 196, W, 182, INK, 5)
    code = (ROOT/"examples/gpio.prain").read_text(encoding="utf8").splitlines()[1:]
    notes = ["Select the RISC-V target.", "Set pin 5 as an output, initially low.",
             "Repeat this block three times.", "Switch the output high.",
             "Count ten delay iterations.", "Switch it low.", "Count ten more iterations.", "Finish the block."]
    g.line(248, 212, 248, 361, "#426067")
    for i, (line, note) in enumerate(zip(code, notes, strict=True)):
        y = 218 + i*19.5
        g.text(14, y, line, 11.6, "boldmono", MANGO if i in (3, 5) else PAPER, maximum=229)
        g.text(265, y, note, 10.5, "regular", "#DAEFED")
    g.label(0, 410, "02    /    BUILD AND RUN")
    g.para(431, "Open PowerShell in the project folder. You need Node.js on Windows and Python 3 in Ubuntu under WSL. Run the first command once. Repeat the second after each edit.", 2)
    g.terminal(464, ["node native/build.mjs --check", "wsl -d Ubuntu --exec python3 -B native/sim.py examples/gpio.prain"])
    g.label(0, 545, "03    /    CHECK THE RESULT")
    waveform(g.at(559))
    g.para(735, "Each HIGH and LOW pair is one pulse. The simulator reaches idle after 179 instructions. A delay of 10 counts loop iterations. Real elapsed time depends on the chip and clock.", 3)
    c.showPage()


def architecture(c):
    g = page(c, 2, "ARCHITECTURE", "How Praini builds a program")
    g.para(131, "The compiler runs on an x86-64 Linux computer. It can generate instructions for that same computer or for a simulated RISC-V processor. The source selects the target.", 2, size=11.8, leading=17.5)
    flow(g.at(172))
    g.title(447, "What self-hosting means")
    g.para(470, "The compiler is written in Praini. Node.js runs a small JavaScript starter and assembles the source in target/praini.prain. The resulting 49,423-byte compiler can then compile that source itself. Try these commands with a fresh output name.", 3)
    g.terminal(521, ["wsl -d Ubuntu --exec ./target/praini target/praini.prain -o target/rebuilt",
                     "wsl -d Ubuntu --exec cmp target/praini target/rebuilt"], 10.3)
    g.para(590, "A silent cmp with exit code 0 means both files match byte for byte. The native compiler can run independently of Node.js, Python, Rust and an external assembler or linker.", 2, color=MUTED)
    g.title(646, "Where the browser editor fits")
    g.para(669, "For arithmetic, open target/prain-studio.html and try this line. Press Ctrl+Enter to print 42. Use the Script menu to switch the keywords and digits to Devanagari.", 2)
    g.terminal(700, ["darshaya karma (gunaya karma 7 karana 6);"])
    g.para(754, "Studio runs a JavaScript preview and exports Linux executables. The native terminal workflow on page 1 handles the hardware examples.", 2, size=10.5, color=MUTED)
    c.showPage()


def instructions(c):
    g = page(c, 3, "MACHINE CODE", "One command, sixteen bytes")
    g.para(131, "In the pulse example, the compiler translates the command below into four RV32I instructions. It writes their bytes directly to the output file.", 2, size=11.8, leading=17.5)
    g.terminal(169, ["uccha karma 5;"], 12)
    g.title(239, "Turn on bit 5")
    g.para(262, "The earlier setup put the GPIO base address 0x10012000 in register x5. The output word is 12 bytes above that address, at 0x1001200C. The mask for bit 5 is 32, or 0x20.", 2)
    g.box(0, 299, W, 30, INK, 3)
    for x, label in [(11, "ADDRESS"), (108, "FILE BYTES"), (217, "RV32I"), (354, "EFFECT")]:
        g.label(x, 318, label, PAPER)
    for i, row in enumerate([
        ("0x80000058", "83 A3 C2 00", "lw x7, 12(x5)", "Read the output word."),
        ("0x8000005C", "93 E3 03 02", "ori x7, x7, 32", "Set bit 5 in the copy."),
        ("0x80000060", "23 A6 72 00", "sw x7, 12(x5)", "Write the word back."),
        ("0x80000064", "0F 00 F0 0F", "fence iorw, iorw", "Order I/O and memory."),
    ]):
        y = 329+34*i
        g.box(0, y, W, 34, WASH if i%2 == 0 else PAPER)
        for j, text in enumerate(row):
            g.text([11,108,217,354][j], y+21, text, 10.2, ["mono","boldmono","mono","regular"][j],
                   TEAL if j == 1 else INK, maximum=[96,108,136,155][j])
    g.line(0, 465, W, 465)
    g.para(487, "The table shows little-endian bytes in file order. Each write updates just the selected bit, assuming a single writer. Pin numbers 0 to 31 identify bits in the simulated GPIO registers.", 2, color=MUTED, size=10.5)
    g.title(549, "Why 39 instructions become 179 steps")
    g.para(573, "The raw file holds 156 bytes, or 39 four-byte instructions. Branches revisit the same instructions inside the pulse and delay loops. Counting each visit and the first idle jump gives 179 executed instructions.", 3)
    g.para(622, "Five setup writes disable the output, clear its alternate function and inversion, set it low and enable it. Six more writes produce the three pulses. Each of the 11 writes has an I/O fence.", 3)
    g.label(0, 680, "SAVE AND RUN THE RAW IMAGE    /    USE A NEW FILENAME")
    g.terminal(694, ["wsl -d Ubuntu --exec ./target/praini examples/gpio.prain -o target/pin.bin",
                     "wsl -d Ubuntu --exec python3 -B native/sim.py target/pin.bin"], 10)
    g.link(0, 768, "RV32I instruction set", ISA)
    g.link(143, 768, "SiFive FE310-G002 GPIO registers, table 50", SIFIVE+"#page=81")
    c.showPage()


def linking(c):
    g = page(c, 4, "MEMORY AND CLOCKS", "Where each word goes")
    g.para(131, "The linked example saves the output register while pin 5 is high. A pointer holds the address of a word in memory. Reading or writing through it accesses that word.", 2, size=11.8, leading=17.5)
    g.terminal(170, ["wsl -d Ubuntu --exec python3 -B native/sim.py examples/linked.prain"])
    memory(g.at(220))
    g.para(440, "The built-in linker resolves one source file. The 854-byte ELF32 file includes headers and symbols. The loader places 280 bytes of code and clears 12 bytes of RAM. The gaps stay untouched.", 3, size=10.8)
    g.title(504, "Follow the pointer")
    g.terminal(519, ["sthapaya karma &samples[1] adhikarana cursor;",
                     "sthapaya karma pins adhikarana *cursor;",
                     "sthapaya karma *cursor adhikarana samples[0];"])
    g.para(605, "The first line stores the address of the second sample in cursor. The next two lines write the pin reading through that address and copy it to the first sample. Both hold 32. Indirect accesses must point to an aligned word in any allocated RAM region.", 3)
    g.title(680, "Two oscillator choices")
    for x, line, desc in [
        (0, "ghati hfrosc karana 6;", "Divide the modeled 72 MHz internal source by six for a nominal 12 MHz."),
        (264, "ghati hfxosc karana 64;", "Poll up to 64 times for the 16 MHz crystal. A timeout stops the program before GPIO setup.")]:
        g.text(x, 703, line, 11.5, "boldmono", TEAL)
        g.para(722, desc, 3, x=x, width=246, size=10.3, leading=14)
    g.link(0, 768, "SiFive FE310-G002 clock generation, chapter 6", SIFIVE+"#page=28")
    c.showPage()


def experiment(c):
    g = page(c, 5, "BENCHMARK", "Praini and C on the same task")
    g.para(131, "Praini finished the build first and made the smallest image. C compiled with -O2 executed seven fewer instructions. Every build produced the same sequence of GPIO writes.", 2, size=11.8, leading=17.5)
    comparison(g.at(172))
    g.title(507, "What the graphs tell you")
    for i, (label, body) in enumerate([
        ("Build time", "The top axis shows ratios. Going from 1 to 10 ms takes the same space as 10 to 100 ms. Praini emits bytes directly. Clang also launches LLD to link the image."),
        ("File size", "Against the size-optimized C build (-Oz), Praini saved 24 bytes, or 13.3%. The comparison counts only the raw program that goes into target memory."),
        ("Execution", "Unicorn checked 11 ordered register writes and 11 fences with two initial register states. Instructions count work through the first idle jump. Pulse duration can differ."),
    ]):
        y = 534+i*53
        g.text(0, y, label, 11.3, "bold", TEAL)
        g.para(y, body, 3, x=89, width=421, size=10.6, leading=14.5)
    g.line(0, 680, W, 680)
    g.label(0, 699, "TEST CONDITIONS    /    AMD RYZEN 7 7735HS    /    UBUNTU 26.04.1 ON WSL2")
    g.para(719, "After three warmups, each configuration ran 33 times in rotating order. Timing includes launching the tools, reading the source and writing the image. Bootstrap and verification ran separately. Startup can dominate a small build. These data cover one simulated program and cannot predict board timing.", 4, size=10.2, leading=14.5, color=MUTED)
    c.showPage()


def history(c):
    g = page(c, 6, "VALIDATION", "What changed in Praini")
    g.para(131, "A separate test compared two versions of the native compiler. The newer version sizes token tables to the input and defers Linux-only work during RISC-V builds.", 2, size=11.8, leading=17.5)
    revisions(g.at(172))
    g.para(369, "The three-pulse build took 12.0% less time. A longer input with 512 explicit output changes took 39.7% less time. Its raw image shrank from 13,416 to 8,280 bytes. The native compiler itself shrank from 51,498 to 49,423 bytes.", 3)
    g.para(432, "The 0.717 ms result and the 0.795 ms on page 5 come from separate runs with different sample counts. Compare versions within each test. Only summary data remain for the earlier revision.", 3, color=MUTED, size=10.7)
    g.title(496, "Repeat the checks")
    for i, (label, body) in enumerate([
        ("Native build", "Run node native/build.mjs --check from the project root. The default run passed 12 checks and skipped two optional checks. Three compiler generations matched byte for byte."),
        ("C comparison", "In Ubuntu, use Python with Unicorn and a RISC-V capable Clang and LLD. The command below writes a new report to benchmarks/local-results.json."),
    ]):
        y = 522+i*61
        g.text(0, y, label, 11.0, "bold", TEAL)
        g.para(y, body, 3, x=92, width=418, size=10.6, leading=14.6)
    g.terminal(623, ["wsl -d Ubuntu --exec python3 -B benchmarks/compare.py"])
    g.label(0, 690, "FILES TO OPEN IN THE PROJECT")
    for i, (name, hint) in enumerate([
        ("docs/start-here.md", "Copy the examples and switch scripts."),
        ("docs/technical.md", "Follow the compiler modules and limits."),
        ("benchmarks/results.json", "Inspect all 99 timed runs and the GPIO traces."),
        ("docs/data/praini-revisions.csv", "Check the earlier paired test summaries."),
    ]):
        g.text(0, 712+18*i, name, 10.2, "mono")
        g.text(211, 712+18*i, hint, 10.1, "regular", MUTED)
    c.showPage()


def render():
    check_data()
    folder = ROOT / "output/pdf"
    folder.mkdir(exist_ok=True, parents=True)
    c = Canvas(str(folder / "praini-guide.pdf"), pagesize=A4, invariant=True)
    c.setTitle("Praini | From Sanskrit-inspired commands to RV32I instructions")
    c.setAuthor("Praini project")
    c.setSubject("Compiler architecture, simulated GPIO, linking and benchmark results")
    for section in [start, architecture, instructions, linking, experiment, history]:
        section(c)
    c.save()
    export_figures()


if __name__ == "__main__":
    render()
