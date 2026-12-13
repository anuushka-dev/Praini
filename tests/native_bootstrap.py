"""Run with python3 -B tests/native_bootstrap.py on x86-64 Linux or WSL."""
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "native"))
from sim import BASE, GPIO, ENABLE, VALUE, IOF, INVERT, MASK, simulate, trace, load
from prci import Clock, PRCI, HFROSCCFG, HFXOSCCFG, PLLCFG

EXTERNAL = "--external" in sys.argv
if EXTERNAL:
    sys.argv.remove("--external")


def run(*command):
    # Neither the compiler nor the compiled programs get a working PATH.
    return subprocess.run(command, cwd=command[0].parent, capture_output=True,
                          env={"PATH": "/nonexistent"}, timeout=8)


class Native(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="praini-check-")
        cls.addClassCleanup(cls.temp.cleanup)
        cls.directory = Path(cls.temp.name)
        cls.compiler = cls.directory / "praini"
        shutil.copyfile(ROOT / "target/praini", cls.compiler)
        cls.compiler.chmod(0o755)
        cls.source = ROOT / "target/praini.prain"
        # All tests below use the third generation.
        for name in ("stage2", "stage3"):
            rebuilt = cls.directory / name
            result = run(cls.compiler, cls.source, "-o", rebuilt)
            if result.returncode or rebuilt.read_bytes() != cls.compiler.read_bytes():
                raise RuntimeError(f"{name} failed to reproduce its parent: {result.stderr!r}")
            cls.compiler = rebuilt
        print("Three identical generations", hashlib.sha256(cls.compiler.read_bytes()).hexdigest(), flush=True)

    def build(self, source, message=None, compiler=None):
        name = str(time.monotonic_ns())
        src, dest = self.directory / (name + ".prain"), self.directory / name
        src.write_text(source, encoding="utf8")
        result = run(compiler or self.compiler, src, "-o", dest)
        if message:
            self.assertEqual(result.returncode, 1, result)
            self.assertIn(message, result.stderr.decode())
            self.assertFalse(dest.exists())
            return
        self.assertEqual(result.returncode, 0, result.stderr)
        return dest

    def test_direct_scripts(self):
        def compile_example(stem):
            return self.build((ROOT / "examples" / (stem + ".prain")).read_text(encoding="utf8"))

        result = run(compile_example("calculator"))
        self.assertEqual((result.returncode, result.stdout), (0, b"15\n9\n36\n4\n"))
        alternating = compile_example("automation").read_bytes()
        self.assertEqual(compile_example("automation_deva").read_bytes(), alternating)
        state, writes, _ = simulate(alternating)
        self.assertEqual(list(trace(writes)),
                         ["GPIO 2 HIGH", "GPIO 2 LOW", "GPIO 3 HIGH", "GPIO 3 LOW"] * 2)
        self.assertEqual((state[ENABLE], state[VALUE]), (12, 0))
        self.assertTrue(all(data != 12 for reg, data in writes if reg == VALUE))
        pico = compile_example("pico2").read_bytes()
        self.assertEqual(len(pico), 224)
        self.assertEqual(compile_example("pico2_deva").read_bytes(), pico)
        self.assertEqual(hashlib.sha256(pico).hexdigest(),
                         "ba433e34a6f61fa816b489b92245179b1d617418a62d85e94635908bdd743936")
        with self.assertRaisesRegex(ValueError, "Pico 2"):
            load(pico)
        elf = self.build("yantra rv32i elf; nirgama karma 2;").read_bytes()
        self.assertEqual(elf, self.build("यन्त्र आरवी३२आई एल्फ। निर्गम कर्म २।").read_bytes())
        self.assertEqual(load(elf)[0], BASE)

    def test_syntax_diagnostics(self):
        for source, error in [
            ("yantra unknown;", "expected rv32i or pico2 after yantra at line 1"),
            ("yantra rv32i;\nnirgama karma 2\nuccha karma 2;", "expected ';' after statement at line 2"),
            ("yantra rv32i;\navartaya karma 2 {\n", "unclosed repeat block at line 2"),
            ("yantra rv32i;\npratiksha karma 250 ms;", "iterations, remove ms at line 2"),
            ("yantra pico2;\nnirgama karma 4;", "requires GP2 at line 2"),
            ("yantra pico2; nirgama karma 2; avartaya karma 3 { uccha karma 2;\n"
             "pratiksha karma 250;", "expected ms at line 2"),
            ("darshaya 5;", "expected karma at line 1"),
            ("sthapaya karma 3 z;", "expected adhikarana at line 1"),
            ("darshaya karma (yojaya karma 2 karma 3);", "expected karana at line 1"),
            ("avartaya karma 3 {\ndarshaya karma 2;", "unclosed block at line 1"),
        ]:
            with self.subTest(source=source):
                self.build(source, error)

    def test_modified_compiler(self):
        src = self.source.read_text(encoding="utf8")
        variant = self.build(src.replace("expected GPIO command at line ", "custom error at line "))
        self.assertNotEqual(variant.read_bytes(), self.compiler.read_bytes())
        self.build("yantra rv32i;\nbad;", "custom error at line 2", variant)

    def test_linux(self):
        sample = (ROOT / "examples/sum.prain").read_text(encoding="utf8")
        self.assertEqual(run(self.build(sample)).stdout, b"5050\n")
        core = """karya guna(n) {
            yadi (n <= 1) { phala 1; }
            phala n * guna(n - 1);
        }
        nirdhara a = [2,3];
        a.sandhaya(4,5);
        a[0] = guna(a[3]);
        nirdhara x = a[0] + a.dairghya;
        darshaya karma x;
        darshaya karma (vyavakalaya karana 8 karma 50);
        darshaya karma (vibhaja karma -9223372036854775808 karana -1);
        darshaya karma (yojaya karma 9223372036854775807 karana 1);
        darshaya karma (vibhaja karana 2 karma -7);
        """
        self.assertEqual(run(self.build(core)).stdout,
                         b"124\n42\n-9223372036854775808\n-9223372036854775808\n-3\n")
        error = run(self.build("darshaya karma (vibhaja karma 7 karana 0);"))
        self.assertEqual(error.returncode, 1)
        self.assertIn(b"division by zero", error.stderr)
        self.build("darshaya karma 9223372036854775808;", "64-bit")
        self.build("darshaya karma x;", "unknown variable")
        self.build("karya f(a) { phala a; } f();", "wrong argument count")
        self.build("avartaya karma 2 { sthapaya karma 3 adhikarana x; } darshaya karma x;", "unknown variable")
        self.assertIn(b"index out of bounds", run(self.build("nirdhara a = []; nirdhara b = a[1];")).stderr)

    def test_scripts(self):
        programs = [
            "darshaya karma 42;", "darśaya karma 42;", "दर्शय कर्म ४२।",
            "দর্শয় কর্ম ৪২;", "ਦਰ੍ਸ਼ਯ ਕਰ੍ਮ ੪੨;", "દર્શય કર્મ ૪૨;",
            "ଦର୍ଶୟ କର୍ମ ୪୨;", "தர்ஶய கர்ம ௪௨;", "దర్శయ కర్మ ౪౨;",
            "ದರ್ಶಯ ಕರ್ಮ ೪೨;", "ദർശയ കർമ ൪൨;",
        ]
        binaries = [self.build(source) for source in programs]
        self.assertEqual(len({p.read_bytes() for p in binaries}), 1)
        self.assertEqual(run(binaries[0]).stdout, b"42\n")

    def test_cli(self):
        self.assertIn(b"usage:", run(self.compiler).stderr)
        old = self.directory / "existing"
        old.write_bytes(b"keep")
        result = run(self.compiler, ROOT / "examples/sum.prain", "-o", old)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(old.read_bytes(), b"keep")
        self.assertNotEqual(run(self.compiler, self.directory / "missing", "-o", old).returncode, 0)

    def test_token_and_source_limits(self):
        # The last token and the error line both exceed an unsigned short.
        src = "\ufeff# Praini\r\n" + "\n" * 65536 + "दर्शय कर्म ४२।"
        self.assertEqual(run(self.build(src)).stdout, b"42\n")
        self.build(src + "\r\n?", "expected statement at line 65539")
        full = src + "#" * (131072 - len(src.encode("utf8")))
        self.assertEqual(run(self.build(full)).stdout, b"42\n")
        self.build(full + "#", "capacity exceeded")
        # Force over 65,536 tokens while staying under the machine code limit.
        dense = "nirdhara a = [" + "0," * 33000 + "1];"
        dense += "nirdhara n = a.dairghya + a[33000]; darshaya karma n;"
        self.assertEqual(run(self.build(dense)).stdout, b"33002\n")

    def test_gpio(self):
        source = (ROOT / "examples/gpio.prain").read_text(encoding="utf8")
        image = self.build(source).read_bytes()
        translated = """यन्त्र rv32i;
        निर्गम कर्म ५।
        आवर्तय कर्म ३ { उच्च कर्म ५। प्रतीक्षा कर्म १०। नीच कर्म ५। प्रतीक्षा कर्म १०। }"""
        self.assertEqual(self.build(translated).read_bytes(), image)
        final, writes, steps = simulate(image)
        self.assertEqual(len(image), 156)
        self.assertEqual(steps, 179)
        self.assertEqual(list(trace(writes)), ["GPIO 5 HIGH", "GPIO 5 LOW"] * 3)
        self.assertEqual(final, {ENABLE: 32, VALUE: 0, IOF: 0, INVERT: 0})
        self.assertEqual(writes[:5], [(ENABLE, 0), (IOF, 0), (INVERT, 0), (VALUE, 0), (ENABLE, 32)])
        with self.assertRaises(ValueError):
            simulate(image, budget=5)

    def test_gpio_isolation(self):
        initial = {ENABLE: 0xFFFFFFFF, VALUE: 0xAAAA5555, IOF: 0xFFFFFFFF, INVERT: 0x99999999}
        for pin in range(32):
            src = f"""yantra rv32i; nirgama karma {pin};
            avartaya karma 2 {{ avartaya karma 3 {{ uccha karma {pin}; nicha karma {pin}; }} }}"""
            final, writes, steps = simulate(self.build(src).read_bytes(), initial)
            mask = 1 << pin
            for reg, data in writes:
                self.assertEqual(data & ~mask, initial[reg] & ~mask)
            self.assertEqual([bool(data & mask) for reg, data in writes[5:] if reg == VALUE], [True, False]*6)
            self.assertTrue(final[ENABLE] & mask)
            self.assertFalse((final[VALUE] | final[INVERT] | final[IOF]) & mask)

    def test_gpio_errors(self):
        for stmt, error in [
            ("nirgama karma 32;", "range at line 2"),
            ("nirgama karma -1;", "unsigned decimal at line 2"),
            ("uccha karma 2;", "use nirgama"),
            ("avartaya karma 0 {}", "positive count"),
            ("pratiksha karma 2048;", "range"),
            ("nirgama karma 2", "unexpected token"),
            ("darshaya karma 42;", "GPIO command"),
            ("avartaya karma 2 { " + "pratiksha karma 1;" * 350 + "}", "branch out of range"),
            ("pratiksha karma 1;" * 1400, "image exceeds"),
        ]:
            self.build("yantra rv32i;\r\n" + stmt, error)

    def test_bounded_storage(self):
        immediates = """nirdhara x = 5 + 6 * 7 - 127 + 128;
        nirdhara y = 9223372036854775807 + 1;
        yadi (x == 48 && y < 0) { darshaya karma x; }
        darshaya karma y;"""
        self.assertEqual(run(self.build(immediates)).stdout, b"48\n-9223372036854775808\n")
        src = """nirdhara a = suchi(2);
        a.sandhaya(0xffffffff, 0x100000000);
        nirdhara x = a[0] + a[1];
        darshaya karma x;
        a.sandhaya(1);"""
        result = run(self.build(src))
        self.assertEqual(result.stdout, b"8589934591\n")
        self.assertEqual(result.returncode, 1)
        self.assertIn(b"capacity exceeded", result.stderr)
        for n in (-1, 262145):
            result = run(self.build(f"nirdhara a = suchi({n});"))
            self.assertIn(b"capacity exceeded", result.stderr)

    def test_array_widths_and_arena(self):
        # Force new mappings between small allocations and revisit earlier arrays.
        program = """nirdhara a = suchi(3, 1);
        a.sandhaya(255, 128, 0);
        nirdhara b = suchi(262144, 4);
        b.sandhaya(0xffffffff, 0x100000001);
        nirdhara c = suchi(2);
        c.sandhaya(-9223372036854775808, 0x100000000);
        nirdhara d = suchi(262144, 1);
        d.sandhaya(1, 2, 3);
        a[0] = -1;
        a[2] = 0x101;
        b[2] = -2;
        d[1] = 0x180;
        nirdhara x = a[0] + a[1] + a[2];
        nirdhara y = b[0] + b[1] + b[2];
        nirdhara z = c[0];
        nirdhara w = c[1] + d[1];
        darshaya karma x;
        darshaya karma y;
        darshaya karma z;
        darshaya karma w;"""
        result = run(self.build(program))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, b"384\n8589934590\n-9223372036854775808\n4294967424\n")

    def test_literal_runs_and_binary_output(self):
        self.assertEqual(self.build("nirdhara a = [1, 2, 255, 0xff];").read_bytes(),
                         self.build("nirdhara a = [१, २, २५५, 0xff];").read_bytes())
        # Two full 127-byte runs plus a tail, then ordinary expressions and
        # further runs. Each path must preserve evaluation order and file bytes.
        values = bytes(range(256))
        literals = ",".join(map(str, values))
        expected = values + bytes([1, 2, 6, 3, 4, 5, 6, 255, 0, 255, 128])
        for width in (", 1", ", 4", ""):
            with self.subTest(width=width):
                program = f"""nirdhara a = suchi({len(expected)}{width});
                a.sandhaya({literals});
                a.sandhaya(1, 2, 2 * 3, 3, 4, a.dairghya - 256, ६, -1, 256, 0xff, 128);
                phalalekha(a);"""
                app = self.build(program)
                dst = app.with_suffix(".bin")
                result = run(app, self.source, "-o", dst)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(dst.read_bytes(), expected)
                result = run(app, self.source, "-o", dst)
                self.assertEqual(result.returncode, 1)
                self.assertIn(b"cannot create output", result.stderr)
                self.assertEqual(dst.read_bytes(), expected)

    def test_narrow_array_errors(self):
        self.build("nirdhara a = suchi(1, 2);", "expected array width 1 or 4")
        self.build("nirdhara a = [1, 2,\n0xzz];", "invalid digit at line 2")
        self.assertEqual(self.build("nirdhara a = suchi(१, ४);").read_bytes(),
                         self.build("nirdhara a = suchi(1, 4);").read_bytes())
        self.build("nirdhara a = [1, 2, 0x];", "expected digits")
        self.build("nirdhara a = [1, 2, 0xgg];", "invalid digit")
        for width in (1, 4):
            for size, action, error in [
                (-1, "", b"capacity exceeded"),
                (262145, "", b"capacity exceeded"),
                (0, "a.sandhaya(1);", b"capacity exceeded"),
                (2, "a.sandhaya(1, 2, 3);", b"capacity exceeded"),
                (2, "a.sandhaya(1, 2); a[2] = 3;", b"capacity exceeded"),
                (2, "a.sandhaya(1); nirdhara x = a[1];", b"index out of bounds"),
                (2, "a.sandhaya(1); nirdhara x = a[-1];", b"index out of bounds"),
                (2, "a[0x100000000] = 3;", b"index out of bounds"),
            ]:
                with self.subTest(width=width, size=size, action=action):
                    result = run(self.build(f"nirdhara a = suchi({size}, {width}); {action}"))
                    self.assertEqual(result.returncode, 1, result.stderr)
                    self.assertIn(error, result.stderr)

    def test_empty_output_and_function_collisions(self):
        for width in ("", ", 1", ", 4"):
            app = self.build(f"phalalekha(suchi(0{width}));")
            out = app.with_suffix(".empty")
            self.assertIn(b"usage", run(app).stderr)
            result = run(app, self.source, "-o", out)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(out.read_bytes(), b"")
        # Identical first/last bytes and lengths deliberately share a bucket.
        source = """nirdhara x = aba() * 10 + aca();
        karya aca() { phala 2; }
        karya aba() { phala 4; }
        darshaya karma x;"""
        self.assertEqual(run(self.build(source)).stdout, b"42\n")
        self.build(source + "karya aca() {}", "duplicate function")
        self.build(source + "ada();", "unknown function")
        self.build("missing();", "unknown function")

    def test_linked_image(self):
        src = (ROOT / "examples/linked.prain").read_text(encoding="utf8")
        image = self.build(src).read_bytes()
        entry, code, regions = load(image)
        self.assertEqual(entry, BASE + 0x100)
        self.assertEqual(regions, [(BASE + 0x800, BASE + 0x808), (BASE + 0x3ffc, BASE + 0x4000)])
        self.assertIn(b"samples\0", image)
        ram = {}
        clk = Clock()
        _, writes, _ = simulate(image, ram=ram, clock=clk)
        self.assertEqual(list(trace(writes)), ["GPIO 5 HIGH", "GPIO 5 LOW"])
        self.assertEqual(ram, {BASE+0x800: 32, BASE+0x804: 32, BASE+0x3ffc: BASE+0x804})
        self.assertEqual((clk.source, clk.divisor, clk.hz), ("hfrosc", 6, 12000000))
        for broken in (image[:45], image[:115], image[:24] + bytes(4) + image[28:],
                       image[:52+24] + bytes([7]) + image[52+25:]):
            with self.assertRaises(ValueError):
                load(broken)

    def test_layout_and_indirection(self):
        for addr in (0x800007fc, 0x80000800, 0x80000804, 0x80001000, 0x80003ff8):
            source = f"""yantra rv32i elf;
            suchaka auto;
            suchaka a adhikarana {addr:#x} karana 2;
            sthapaya karma &a[1] adhikarana auto;
            sthapaya karma 0xfffff800 adhikarana *auto;
            sthapaya karma *auto adhikarana a;"""
            raw = self.build(source).read_bytes()
            ram = {}
            simulate(raw, ram=ram)
            self.assertEqual(ram[addr], 0xfffff800)
            self.assertEqual(ram[addr+4], 0xfffff800)
            self.assertEqual(ram[BASE+0x3ff4 if addr == BASE+0x3ff8 else BASE+0x3ffc],addr+4)
        # Force the JAL displacement through bits 11 and 12.
        far = """yantra rv32i elf;
        suchaka p; suchaka a;
        sthapaya karma &a adhikarana p;
        sthapaya karma 123 adhikarana *p;
        """ + "pratiksha karma 1;" * 420
        simulate(self.build(far).read_bytes(), ram=ram)
        self.assertEqual(ram[BASE+0x3ff8], 123)
        for invalid in (BASE, BASE+0x1004, BASE+0x3ffd, GPIO + VALUE, 0):
            src = f"""yantra rv32i elf;
            suchaka p; suchaka a adhikarana 0x80001000;
            sthapaya karma {invalid} adhikarana p;
            sthapaya karma 0 adhikarana *p;"""
            with self.assertRaisesRegex(ValueError, "Pointer trap"):
                simulate(self.build(src).read_bytes())

    def test_invalid_layout(self):
        for stmt, diagnostic in [
            ("arambha 0x80000001;", "invalid DTIM"),
            ("arambha 0x80004000;", "invalid DTIM"),
            ("suchaka a adhikarana 0x80000000;", "overlaps data"),
            ("suchaka a adhikarana 0x80000801;", "unaligned"),
            ("suchaka a adhikarana 0x80003ffc karana 2;", "outside DTIM"),
            ("suchaka a adhikarana 0x20000000;", "outside DTIM"),
            ("suchaka a adhikarana 0x1001200c; sthapaya karma 1 adhikarana a;", "read-only"),
            ("suchaka a; suchaka a;", "duplicate"),
            ("suchaka _start;", "duplicate"),
            ("suchaka a adhikarana 0x80000104; suchaka b adhikarana 0x80000100 karana 2;", "overlapping"),
            ("suchaka a; sthapaya karma 1 adhikarana a[1];", "out of bounds"),
            ("sthapaya karma 1 adhikarana missing;", "undefined pointer"),
            ("suchaka a; sthapaya karma 0x100000000 adhikarana a;", "out of range"),
            ("ghati hfrosc karana 0;", "divider"),
            ("ghati hfrosc karana 65;", "out of range"),
            ("ghati hfxosc karana 0;", "timeout"),
        ]:
            self.build("yantra rv32i elf;\n" + stmt, diagnostic)

    def test_oscillators(self):
        for n in (1, 2, 5, 6, 63, 64):
            clock = Clock()
            clock.registers[HFROSCCFG] = 0xc00b0004
            simulate(self.build(f"yantra rv32i; ghati hfrosc karana {n};").read_bytes(), clock=clock)
            self.assertEqual(clock.divisor, n)
            self.assertEqual(clock.registers[HFROSCCFG], 0xc00b0000 + n - 1)
        image = self.build((ROOT / "examples/crystal.prain").read_text(encoding="utf8")).read_bytes()
        for delay in (0, 1, 64):
            clock = Clock(delay)
            state, _, _ = simulate(image, clock=clock)
            self.assertEqual(clock.source, "hfxosc")
            self.assertEqual(clock.hz, 16000000)
            self.assertEqual(state[VALUE], 32)
        for delay in (None, 65):
            clock = Clock(delay)
            with self.assertRaisesRegex(ValueError, "timeout"):
                simulate(image, clock=clock)
            self.assertEqual(clock.source, "hfrosc")
            self.assertEqual([offset for offset, _ in clock.writes], [HFXOSCCFG])
        with self.assertRaises(ValueError):
            clock.write(PLLCFG, clock.registers[PLLCFG] | 1 << 16)

    @unittest.skipUnless(EXTERNAL, "optional GNU ELF and Unicorn comparison")
    def test_elf_and_clock_independent(self):
        from unicorn import Uc, UC_ARCH_RISCV, UC_MODE_RISCV32
        from unicorn.riscv_const import UC_RISCV_REG_PC
        for name in ("linked", "crystal"):
            path = self.build((ROOT / f"examples/{name}.prain").read_text(encoding="utf8"))
            entry, code, regions = load(path.read_bytes())
            if name == "linked":
                syms = subprocess.check_output(["riscv64-linux-gnu-nm","-n",path], text=True)
                for expected in ("80000100 T _start","80000800 B samples","80003ffc B cursor","1001200c A pins"):
                    self.assertIn(expected, syms)
                extracted = self.directory / "linked.bin"
                subprocess.run(["riscv64-linux-gnu-objcopy","-O","binary","-j",".text",path,extracted], check=True)
                self.assertEqual(extracted.read_bytes(),code)
            cpu = Uc(UC_ARCH_RISCV, UC_MODE_RISCV32)
            cpu.mem_map(BASE,16384)
            cpu.mem_map(GPIO,4096)
            cpu.mem_map(PRCI,4096)
            cpu.mem_write(entry, code)
            for offset, value in Clock().registers.items():
                cpu.mem_write(PRCI+offset, value.to_bytes(4,"little"))
            def word(addr):
                return int.from_bytes(cpu.mem_read(addr,4),"little")
            idle = entry + len(code) - 4
            if name == "crystal":
                # Start with a missing crystal. Execution must park before GPIO setup.
                cpu.emu_start(entry,idle,count=500)
                self.assertNotEqual(cpu.reg_read(UC_RISCV_REG_PC),idle)
                self.assertEqual(word(GPIO + ENABLE),0)
                self.assertEqual(word(PRCI + PLLCFG), Clock().registers[PLLCFG])
                # The peripheral asserts ready after the enable/fence instructions.
                cpu.emu_start(entry,entry+16,count=5)
                cpu.mem_write(PRCI + HFXOSCCFG, (0xc0000000).to_bytes(4,"little"))
                cpu.emu_start(entry+16,idle,count=100)
                self.assertEqual(word(PRCI + PLLCFG),0x70df1)
                self.assertEqual(word(GPIO + VALUE), 32)
            else:
                cpu.emu_start(entry, idle, count=500)
                self.assertEqual(word(PRCI + HFROSCCFG),0xc0100005)
                self.assertEqual(word(BASE+0x3ffc), BASE+0x804)
                self.assertEqual([word(BASE+0x800),word(BASE+0x804)],[32,32])
            self.assertEqual(cpu.reg_read(UC_RISCV_REG_PC), idle)

    @unittest.skipUnless(EXTERNAL, "optional GNU assembler and Unicorn comparison")
    def test_independent(self):
        from unicorn import Uc, UC_ARCH_RISCV, UC_MODE_RISCV32, UC_HOOK_MEM_WRITE
        from unicorn.riscv_const import UC_RISCV_REG_PC
        assembler = "riscv64-linux-gnu-"
        obj = self.directory / "gpio.o"
        raw = self.directory / "reference.bin"
        subprocess.run([assembler+"as", "-march=rv32i", "-mabi=ilp32", "-mno-relax",
                        ROOT / "tests/gpio.S", "-o", obj], check=True)
        subprocess.run([assembler+"objcopy", "-O", "binary", "-j", ".text", obj, raw], check=True)
        image = self.build((ROOT / "examples/gpio.prain").read_text(encoding="utf8")).read_bytes()
        self.assertEqual(image, raw.read_bytes())
        cpu = Uc(UC_ARCH_RISCV, UC_MODE_RISCV32)
        cpu.mem_map(BASE, 16384)
        cpu.mem_map(GPIO, 4096)
        cpu.mem_write(BASE, image)
        writes = []
        def record(cpu, access, address, size, value, data):
            self.assertEqual(size, 4)
            writes.append((address - GPIO, value & MASK))
        cpu.hook_add(UC_HOOK_MEM_WRITE, record)
        idle = BASE + len(image) - 4
        cpu.emu_start(BASE, idle, count=1000)
        self.assertEqual(cpu.reg_read(UC_RISCV_REG_PC), idle)
        self.assertEqual(writes, simulate(image)[1])


if __name__ == "__main__":
    unittest.main(verbosity=2)
