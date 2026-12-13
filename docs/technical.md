# Praini technical reference

[Five-minute guide](start-here.md) · [Printable guide](../output/pdf/praini-guide.pdf) · [Native command reference](../native/README.md) · [Measurements and earlier versions](measurements.md)

Praini runs on **x86-64 Linux**, including Ubuntu under WSL. It can compile itself for that host and cross-compile a small hardware language for **RV32I**. The hardware examples run in a simulator that models selected SiFive FE310-G002 registers.

## From source to machine code

![The native compiler reads Praini source, selects a target and writes a Linux executable or an RV32I image.](figures/compiler-flow.png)

[native/build.mjs](../native/build.mjs) uses Node.js and a [JavaScript seed](../compiler/seed.js) to bootstrap the first native compiler. It combines the [keyword dictionary](../compiler/lipi.prain) and Praini modules into `target/praini.prain` and writes `target/praini`. Run the build again after editing individual modules.

The resulting Linux executable can recompile the combined source on its own. It uses Linux system calls for file access, allocation and exit. Native code generation requires no Rust or C compiler, assembler or external linker. See the [syntax guide](syntax.md) for all target forms. The diagram above shows the Linux and simulator paths. The Pico 2 path emits a callable function for the SDK harness.

The compiler reads up to 128 KiB of source. Tokenizing the whole file lets it track the source line for each diagnostic. The compiler runs as one local process. The modules below are functions within that process, so a normal build has no network or service dependencies.

| Module | Responsibility |
| --- | --- |
| [pada.prain](../native/pada.prain) | Tokenize the full UTF-8 source, recording byte spans and line numbers. Compare identifiers byte for byte. |
| [praini.prain](../native/praini.prain) | Select the backend from the opening tokens. The output filename is independent of the format. |
| [mula.prain](../native/mula.prain), [vakya.prain](../native/vakya.prain), [yantra.prain](../native/yantra.prain) | Compile expressions, functions and statements and supply Linux runtime routines. The default output is an x86-64 ELF executable. |
| [rv32i.prain](../native/rv32i.prain) | Check hardware commands and encode instructions directly. `yantra rv32i;` writes a raw image starting at `0x80000000`. |
| [pico2.prain](../native/pico2.prain) | Enforce the GP2 loopback test syntax and emit an RV32I function for the Pico 2. The board adapter supplies a delay callback and sample buffer. |
| [rvlink.prain](../native/rvlink.prain), [rvelf.prain](../native/rvelf.prain) | Assign addresses and resolve local references. `yantra rv32i elf;` adds ELF32 headers, loadable regions and symbols. |

**Studio has its own build.** [studio/build.mjs](../studio/build.mjs) checks that its Praini compiler reproduces the same JavaScript across generations. A [browser worker](../studio/worker.js) executes generated JavaScript for previews. Studio can also show generated Rust and export Linux x86-64 executables. Use the native compiler for RV32I. The arithmetic vocabulary has 11 writing options. Hardware commands such as `uccha` accept Roman and Devanagari spellings. Keep `hfrosc` and `hfxosc` in ASCII.

## One GPIO command in 16 bytes

In [gpio.prain](../examples/gpio.prain), `nirgama karma 5;` configures bit 5 and leaves the GPIO base `0x10012000` in register `x5`. The output value register sits 12 bytes above it, at `0x1001200C`. The following bytes from `target/gpio.bin` implement `uccha karma 5;` at addresses `0x80000058` through `0x80000067`.

| Address | Bytes in memory order | RV32I instruction | Effect |
| --- | --- | --- | --- |
| `0x80000058` | `83 A3 C2 00` | `lw x7, 12(x5)` | Read the output word. |
| `0x8000005C` | `93 E3 03 02` | `ori x7, x7, 32` | Set bit 5 using the mask `0x20`. |
| `0x80000060` | `23 A6 72 00` | `sw x7, 12(x5)` | Write the modified word. |
| `0x80000064` | `0F 00 F0 0F` | `fence iorw, iorw` | Order the access before later memory and I/O operations. |

The image uses little-endian [RV32I encodings](https://docs.riscv.org/reference/isa/v20260120/unpriv/rv32.html). Read-modify-write preserves other bits assuming a single writer. Pin numbers 0–31 identify register bits. Board wiring determines which signals are exposed. See the [SiFive GPIO register map, table 50](https://www.scs.stanford.edu/~zyedidia/docs/sifive/sifive-fe310.pdf#page=81).

The 156-byte image contains 39 instructions. Loops reuse those instructions, so the [simulator](../native/sim.py) executes 179 steps including the first idle jump, `jal x0, 0`. It reports six transitions from 11 writes because five writes configure the pin. Delay and repeat counts range from 1 to 2,047. Registers `x9` through `x31` support 23 nested repeat loops. The compiler rejects backward branches beyond 4,096 bytes.

## Linking, RAM and pointers

The linker resolves one source file. It places code and data within 16 KiB of data tightly integrated memory (DTIM) at `0x80000000`–`0x80003FFF`. It reserves fixed locations first, then places automatic allocations in free space from the top down. Generated RV32I code uses registers for temporaries and requires no stack or heap.

![The linked example places code at 0x80000100, samples at 0x80000800 and cursor at 0x80003FFC.](figures/memory-map.png)

In [linked.prain](../examples/linked.prain), `arambha 0x80000100;` selects the entry point. The ELF file spans 854 bytes including metadata. The loader maps 280 bytes of code through `0x80000217` and zeroes 12 bytes of RAM. These three statements capture the output while pin 5 is high.

```text
sthapaya karma &samples[1] adhikarana cursor;
sthapaya karma pins adhikarana *cursor;
sthapaya karma *cursor adhikarana samples[0];
```

1. The word `cursor` at `0x80003FFC` receives the address `0x80000804`.
2. Reading `pins` accesses the output register. Writing through `*cursor` stores `0x20` in `samples[1]`.
3. Copying through the pointer leaves both samples equal to 32. The pin then goes low.

The linker accepts up to 128 declarations and rejects misalignment, overlap and invalid literal indices. Generated pointer checks trap with `EBREAK` unless the address is word-aligned and lies in **any** allocated RAM region. A pointer can therefore cross from one declared object to another. Peripheral aliases allow direct reads only.

This linker accepts one Praini source file. It cannot import external object files, libraries or a board startup package. For raw images the simulator provides zeroed RAM. For ELF32 the loader uses the program headers to initialize the declared regions.

## Clock model

Place at most one `ghati` command after declarations and before executable statements. The [clock model](../native/prci.py) implements selected [SiFive clock controls](https://www.scs.stanford.edu/~zyedidia/docs/sifive/sifive-fe310.pdf#page=28) at `0x10008000`.

- `ghati hfrosc karana 6;` preserves trim and divides the nominal 72 MHz ring oscillator by six for 12 MHz. Valid divisors are 1–64.
- [crystal.prain](../examples/crystal.prain) uses `ghati hfxosc karana 64;` to poll up to 64 times for the modeled 16 MHz crystal. Valid limits are 1–2,047 reads. It selects the crystal through the reset PLL bypass path only after readiness. A timeout leaves the processor idle on the internal clock before any GPIO writes.

The simulator models startup with register reads. It omits PLL synthesis, board calibration, interrupts and electrical timing. Delay counts have no guaranteed duration in microseconds. The default instruction budget is one million steps. The simulator stops at the idle loop and reports an error on an unsupported instruction, trap or exhausted budget.

## Verification

Run these commands from the project root in Linux or Ubuntu WSL. The last command deliberately exercises a timeout and should exit with a nonzero status.

```sh
node native/build.mjs --check
python3 -B native/sim.py examples/linked.prain
python3 -B native/sim.py examples/crystal.prain --no-crystal
```

The [test suite](../tests/native_bootstrap.py) compares three compiler generations byte for byte, tests a changed compiler source and checks the generated programs. Add `--external` to the build command with GNU RISC-V binutils and Python Unicorn installed to compare the GPIO image against [independent assembly](../tests/gpio.S) and run additional emulator checks.

## Comparing Praini and C

The [recorded measurements](../benchmarks/results.json) cover one three-pulse program on a Ryzen 7 7735HS under WSL2. Each configuration ran three warmups and 33 timed builds in rotating order. Image size counts the raw RV32I bytes. Instruction counts include the first idle jump.

| Build | Median build time | Raw bytes | Executed instructions |
| --- | ---: | ---: | ---: |
| Praini | 0.795 ms | 156 | 179 |
| C with Clang 21.1.8 `-Oz` | 100.921 ms | 180 | 202 |
| C with Clang 21.1.8 `-O2` | 103.128 ms | 256 | 172 |

![Build time, raw image size and executed instructions for the same three GPIO pulses.](figures/compiler-comparison.png)

Praini produced the smallest image and shortest build. Clang `-O2` executed seven fewer instructions. Unicorn verified the same 11 ordered GPIO writes and accompanying fences with both zeroed and preset registers. The writes occur at different instruction counts. Actual cycle counts and pulse durations require hardware measurements.

Timing includes process startup, source reading and image writing. Praini emits the image directly. The [C build](../benchmarks/gpio.c) also launches LLD. Tool startup can dominate a program this small. These results apply to this workload and toolchain.

After the native build, follow the [benchmark setup](../benchmarks/README.md) and run `python3 -B benchmarks/compare.py`. Compare `benchmarks/local-results.json` with the recorded samples, commands, hashes and register traces.
