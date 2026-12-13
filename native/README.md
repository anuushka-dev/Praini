# Praini native compiler

The compiler runs on x86-64 Linux, including Ubuntu WSL. It can compile its own source and cross-compile small GPIO programs into RV32I machine instructions. The CPU running the compiler and the CPU being simulated are different.

See the [syntax rules](../docs/syntax.md) and [grammar](../docs/praini.ebnf). The native compiler also accepts `yantra pico2;` and `यन्त्र पिको२।` directly. This profile produces a function for the [board test harness](../hardware/pico2/README.md). The FE310 simulator below accepts only the `rv32i` profile.

## Pulse one output

```text
yantra rv32i;
nirgama karma 5;
avartaya karma 3 {
    uccha karma 5;
    pratiksha karma 10;
    nicha karma 5;
    pratiksha karma 10;
}
```

In PowerShell, run `node native/build.mjs --check` from the project root. This produces the compiler and runs the example. For day-to-day use, edit [the example](../examples/gpio.prain) and run `wsl -d Ubuntu --exec python3 -B native/sim.py examples/gpio.prain`. A temporary image is compiled on each run. The simulator reads machine instructions, so it also accepts a previously compiled `.bin` file.

| Roman spelling | Devanagari | Meaning |
| --- | --- | --- |
| `yantra rv32i;` | `यन्त्र rv32i।` | Select this simulated hardware profile on the first non-comment line |
| `nirgama karma 5;` | `निर्गम कर्म ५।` | Configure output 5, initially low |
| `uccha karma 5;` | `उच्च कर्म ५।` | Drive output 5 high |
| `nicha karma 5;` | `नीच कर्म ५।` | Drive output 5 low |
| `pratiksha karma 10;` | `प्रतीक्षा कर्म १०।` | Run 10 delay loop iterations |
| `avartaya karma 3 { ... }` | `आवर्तय कर्म ३ { ... }` | Repeat the block three times |

The hardware grammar accepts literal pin indices 0–31 and literal counts 1–2047. Configure each pin outside loops before driving it. Delay counts are iterations. Their duration on a board depends on the CPU clock, pipeline and memory. The compiler rejects unsupported statements, nesting beyond 23 loop counters, branches outside the B-type range and images above 16 KiB. Source errors report the line. Output paths must be new.

## Addresses, pointers and linking

`yantra rv32i;` produces a flat image at `0x80000000`. Choose `yantra rv32i elf;` to have the built-in linker write a little-endian RISC-V ELF32 executable with an entry point, named symbols, executable code and separate writable, zero-initialized RAM regions. The linker resolves one Praini source file and patches local calls and branches. It has no external object or archive input. The RV32I subset uses registers for temporaries and loop counters, with zero stack or heap allocation on the simulated target.

Try [linked.prain](../examples/linked.prain) from the project root.

```powershell
wsl -d Ubuntu --exec python3 -B native/sim.py examples/linked.prain
wsl -d Ubuntu --exec ./target/praini examples/linked.prain -o target/my-layout.elf
wsl -d Ubuntu --exec python3 -B native/sim.py target/my-layout.elf
```

| Source | Meaning |
| --- | --- |
| `arambha 0x80000100;` | Set the ELF entry address. Place it immediately after the target line. |
| `suchaka samples adhikarana 0x80000800 karana 2;` | Reserve two 32-bit words at an aligned address. |
| `suchaka cursor;` | Allocate one word in the highest available space. |
| `suchaka pins adhikarana 0x1001200c;` | Bind a read-only pointer to the GPIO output value register. |
| `sthapaya karma &samples[1] adhikarana cursor;` | Store the address of the second word, `0x80000804`, in the cursor. |
| `sthapaya karma pins adhikarana *cursor;` | Read the register and store the value through the cursor. |
| `sthapaya karma *cursor adhikarana samples[0];` | Read through the cursor and copy to the first word. |

Declare up to 128 symbols before the clock and executable statements. Addresses accept decimal or `0x` hexadecimal. All words use four-byte alignment. The optional `karana` count is in words. Fixed reservations are placed first, then automatic reservations from high to low. ELF metadata occupies file space only. For the example, `_start` begins at `0x80000100`, `samples` uses eight bytes at `0x80000800` and `cursor` uses four at `0x80003ffc`. Gaps between regions stay untouched. The ELF loader clears allocated words. With raw images, provide zeroed RAM as the simulator does.

[rvlink.prain](rvlink.prain) rejects overlapping memory, invalid addresses, misalignment and literal index errors. Indirect accesses share a generated check that traps with `EBREAK` on an unaligned address or one outside all allocated RAM regions. This checks region membership, not ownership by a particular symbol. GPIO and PRCI register pointers allow direct reads only. Use the commands for register changes. [rvelf.prain](rvelf.prain) records each region as a program header and a section and publishes each symbol. Optional GNU tools can inspect the result with `riscv64-linux-gnu-readelf -l -s target/my-layout.elf`.

## Oscillators

Put at most one clock command after declarations and before the program. The profile assumes FE310-G002 reset settings. [SiFive manual v1p4, chapter 6](https://www.scs.stanford.edu/~zyedidia/docs/sifive/sifive-fe310.pdf#page=30) describes the oscillator and PLL controls. The simulator models PRCI at `0x10008000` and assumes a nominal 72 MHz internal source and 16 MHz crystal.

- `ghati hfrosc karana 6;` changes the internal divider to six, giving a modeled 12 MHz. Dividers 1–64 encode as 0–63 in HFROSCCFG bits 5–0. The generated read-modify-write preserves trim and enable.
- `ghati hfxosc karana 64;` enables the external oscillator at offset 4 and allows up to 64 ready-bit reads. The bound can be 1–2047. On success it selects the crystal through the reset PLL bypass path at offset 8. The reset output divider at offset 12 is one. On timeout the CPU idles on the internal oscillator before any GPIO operation.

Run `wsl -d Ubuntu --exec python3 -B native/sim.py examples/crystal.prain --no-crystal` to test the timeout. A nonzero status is expected. The model excludes PLL frequency synthesis, board-specific calibration and wall-clock delay guarantees.

## Hardware assumptions

[The RV32I specification](https://docs.riscv.org/reference/isa/unpriv/rv32.html) defines instruction encodings. [SiFive's FE310-G002 Manual v1p0, chapter 4](https://starfivetech.com/uploads/fe310-g002-manual-v1p0.pdf#page=24) supplies the simulated memory map. The simulator loads a little-endian image at `0x80000000` in 16 KiB of instruction-accessible memory. The final `jal x0, 0` idles. The compiler emits only base integer instructions with four-byte alignment.

[Chapter 17, tables 51 and 52](https://starfivetech.com/uploads/fe310-g002-manual-v1p0.pdf#page=80) defines GPIO at `0x10012000`. The code uses aligned word loads and stores, masks and I/O fences. Setup disables the selected output, clears its alternate function and inversion, sets it low and enables it. Register offsets are `0x08` for output enable, `0x0C` for output value, `0x38` for IOF enable and `0x40` for inversion. Read-modify-write assumes one writer. GPIO indices refer to register bits. Exposed pins and LED polarity depend on the board.

[sim.py](sim.py) models the supported GPIO registers, memory, [clock controls](prci.py) and the instruction subset emitted by [rv32i.prain](rv32i.prain). It stops after a million instructions, on unsupported operations or at the idle instruction. This simulator omits boot ROM, flash programming, timers, interrupts and electrical behavior. No physical board is selected or flashed.

## Verify or rebuild without Node.js

After the first bootstrap, the combined source `target/praini.prain` and the native executable `target/praini` are sufficient. In a Linux shell from the project root, choose unused output names.

```sh
./target/praini target/praini.prain -o target/next
./target/next target/praini.prain -o target/next-again
cmp target/next target/next-again
./target/next examples/sum.prain -o target/total
./target/total
./target/next examples/gpio.prain -o target/pulse.bin
python3 -B native/sim.py target/pulse.bin
```

[build.mjs](build.mjs) uses the original JavaScript seed for the first generation. It collects the shared byte and ELF writers, the Studio keyword table and the native Praini modules. Run it again to pick up edits to individual module files. Direct native rebuilds take the combined source as input. The generated compiler uses Linux system calls for file access, allocation, output and exit. It launches no other compiler.

The native implementation is a small dialect of the Praini core. [pada.prain](pada.prain) reads UTF-8 spans and recognizes named roles. [mula.prain](mula.prain) lowers functions, expressions, strings and arrays. [vakya.prain](vakya.prain) implements statements, control flow and role-based arithmetic. [yantra.prain](yantra.prain) supplies the x86-64 runtime. [praini.prain](praini.prain) selects the target. The existing browser compiler remains separate and supports the editor language.

Native core constraints include 128 KiB of source, 262,144 elements per array and 262,144 bytes per generated Linux executable. Arrays have process lifetime. String lengths and offsets count UTF-8 bytes. Identifiers compare by exact spelling. Core programs must use matching types for string and array operations. Use trusted programs only. The full JavaScript-backed core's objects, maps, regular expressions and general Unicode normalization are outside this subset.

In [v2](../docs/v2.md), `suchi(n)` stores signed 64-bit values. Use `suchi(n, 1)` for unsigned bytes or `suchi(n, 4)` for unsigned 32-bit values. The second argument must be a single literal digit in a supported script. Narrow writes keep the low bits, so writing −1 to a byte array stores 255. Each array starts empty. Reading requires an index below the current length. Writing at the current length appends one element when capacity permits. `phalalekha(a)` writes one low byte per element into a new file.

## Automated checks

Use `wsl -d Ubuntu --exec python3 -B tests/rv_bench.py` to time complete native builds on the Linux filesystem. Supply an optional previous compiler path to interleave both versions. Timings include process startup, source reading, code generation and writing the image. Each run verifies that the output stays deterministic. The benchmark also checks the simulated GPIO trace. The embedded compiler now allocates its token tables according to source length, defers Linux-only tables and uses `suchi(n)` for bounded arrays.

`python3 -B tests/native_bootstrap.py` rebuilds two generations, checks byte identity and tests a compiler with changed source. It also tests arithmetic, scripts, malformed input, pin isolation and repeat loops with no tool search path for the native programs.

`python3 -B tests/native_bootstrap.py --external` additionally uses GNU RISC-V binutils (`riscv64-linux-gnu-as`, `riscv64-linux-gnu-nm` and `riscv64-linux-gnu-objcopy`) and Python Unicorn with RV32 support. It checks the pulse image against [independent assembly](../tests/gpio.S), compares GPIO writes, verifies the linked symbols and runs the memory and clock examples on a second emulator. These tools are optional for normal builds.
