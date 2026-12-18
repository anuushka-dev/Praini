# Praini

Praini is a Sanskrit-inspired language with a self-hosting compiler for x86-64 Linux. It accepts Roman and Devanagari scripts, emits RISC-V programs for a GPIO simulator and can generate a callable function for the Raspberry Pi Pico 2. Prain Studio runs a smaller arithmetic language in the browser.

[Getting started](docs/start-here.md) · [Language reference](docs/syntax.md) · [Native compiler v2](docs/v2.md) · [Linux and WSL bundle](output/v2/praini-v2-linux-x86_64.tar.gz)

## Run in GitHub Codespaces

[Open Prain Studio in Codespaces](https://codespaces.new/anuushka-dev/Praini). Choose `phase1` and select **Automatic demo** under **Dev container configuration**. Click **Create codespace**. Setup starts the project and checks that it responds. Open `.devcontainer/demo/startup.log` to see progress and look for `Ready`. Keep ports private.

For manual startup, use the default configuration and run this in **Terminal → New Terminal** from the repository root.

```sh
bash .devcontainer/run.sh
```

When the server is ready, open **Ports → 8010 → Open in Browser**. Look for **Three identical generations** in the startup log or terminal. Append `/prain-studio.html` to the forwarded URL. In Prain Studio, click **Run preview** to try the calculator. The launcher builds the compiler and runs the GPIO simulations on x86-64 Linux. No board or WSL command is needed.

For manual runs, press **Ctrl+C** to stop the server. For either mode, save your changes and [stop the codespace](https://github.com/codespaces) to end compute usage. The automatic demo starts again when you resume the codespace.

## One program, two scripts

These lines set a simulated output high, wait and set it low again. The full examples include the target and output declarations.

| [Roman example](examples/automation.prain) | [Devanagari example](examples/automation_deva.prain) |
| --- | --- |
| `uccha karma 2;` | `उच्च कर्म २।` |
| `pratiksha karma 10;` | `प्रतीक्षा कर्म १०।` |
| `nicha karma 2;` | `नीच कर्म २।` |

The [bootstrap tests](tests/native_bootstrap.py) compare the compiled examples byte for byte. They also check that successive generations of the compiler reproduce the same executable.

On the same compiler source, the median build time fell from 5.51 to 3.52 ms across 101 builds per version on an AMD Ryzen 7 7735HS under Ubuntu WSL2. The [measurement notes](docs/v2.md#measured-results) describe the workloads, memory use and output sizes.

## Write a script and compile it directly

Read the [syntax rules and examples](docs/syntax.md) or the [formal grammar](docs/praini.ebnf). Start with the [Roman script](examples/automation.prain) or [Devanagari script](examples/automation_deva.prain). Both alternate two simulated outputs and produce identical machine code.

```powershell
node native/build.mjs
wsl -d Ubuntu --exec ./target/praini examples/automation.prain -o target/signals.bin
wsl -d Ubuntu --exec python3 -B native/sim.py target/signals.bin
```

Run these from the project root. Build the compiler once, then choose a new output path for each compile. The first command in your source selects the output format. For example, `yantra pico2;` emits a callable function for the [Pico 2 firmware](hardware/pico2/README.md).

## Guides and graphs

- [Start here](docs/start-here.md) to print 42, switch scripts and pulse a virtual pin.
- [Read the illustrated guide](output/pdf/praini-guide.pdf) for a printable walkthrough of the compiler, memory layout and measurements.
- [Explore the technical reference](docs/technical.md) to trace a command down to the emitted bytes and inspect the linked program.
- [Compare Praini with C](docs/technical.md#comparing-praini-and-c), [repeat the experiment](benchmarks/README.md) or [see how the native compiler changed](docs/measurements.md).
- [Prepare the Raspberry Pi Pico 2 test](hardware/pico2/README.md) with the [RAM-only firmware](output/pico2/praini-pico2-ram.uf2), wiring diagram and USB checker. Offline checks passed. Physical verification is pending.

## Native compiler and simulated GPIO

From the project folder in PowerShell, build and test with one command. This uses Node.js for the initial bootstrap and Python 3 in Ubuntu WSL for the checks.

```powershell
node native/build.mjs --check
```

The checks compile and simulate three programs. [gpio.prain](examples/gpio.prain) pulses pin 5 three times. [linked.prain](examples/linked.prain) places code at `0x80000100`, divides the internal oscillator by six and saves a GPIO reading through a checked pointer. [crystal.prain](examples/crystal.prain) waits for an external crystal. To try any one after editing it, run its command again.

```powershell
wsl -d Ubuntu --exec python3 -B native/sim.py examples/gpio.prain
wsl -d Ubuntu --exec python3 -B native/sim.py examples/linked.prain
wsl -d Ubuntu --exec python3 -B native/sim.py examples/crystal.prain
```

The compiler itself runs independently of Node.js, Python and Rust. It writes a **new file** and rejects existing output paths. The first command below builds a raw RV32I image. The second compiles the compiler's own Praini source into another x86-64 Linux executable.

```powershell
wsl -d Ubuntu --exec ./target/praini examples/gpio.prain -o target/my-pulse.bin
wsl -d Ubuntu --exec ./target/praini target/praini.prain -o target/my-compiler
wsl -d Ubuntu --exec cmp target/praini target/my-compiler
```

See the [native compiler guide](native/README.md) for the instruction set, register map, tests and current limits. The GPIO example targets a simulator and has no board startup or flashing step.

## Prain Studio

Open `target/prain-studio.html` in a browser. The calculator starts with 12 and 3. Change either number, then press **Ctrl+Enter** or click **Run preview**. The four lines show the sum, difference, product, and integer quotient.

Choose a **Script** above the editor to rewrite the keywords and digits. Variable names and comments keep their original spelling. You can also mix scripts in a program. Praini supports plain Roman letters, IAST with diacritics, Devanagari, Bengali, Gurmukhi, Gujarati, Odia, Tamil, Telugu, Kannada, and Malayalam.

These three lines each print `42`.

```text
darshaya karma (gunaya karma 7 karana 6);
दर्शय कर्म (गुणय कर्म ७ करण ६)।
દર્શય કર્મ (ગુણય કર્મ ૭ કરણ ૬);
```

The bundled page works offline. **Machine code** updates as you type. Choose **Binary** or **Hex** to inspect up to 512 bytes starting at the program's entry point. **Download ELF** saves the entire executable as `main.elf`. To run it, open PowerShell in the download folder and enter these commands.

```powershell
wsl -d Ubuntu --exec chmod +x ./main.elf
wsl -d Ubuntu --exec ./main.elf
```

**Run preview** executes a JavaScript preview inside a browser worker. **Generated Rust** shows the optional Rust translation, and **Compiler source** shows the Praini modules. The editor accepts up to 64 KiB of UTF-8 source. The preview stops after 3 seconds or 1,000 output lines.

## How Studio works

The compiler uses local modules. Each module handles a single stage and passes data to the next through memory. Deploying the stages as microservices would require servers, message formats, and network calls for each build.

| Praini module | Job |
| --- | --- |
| [mula.prain](compiler/mula.prain) | Reads characters, numbers, and punctuation. Compiles the core notation used to write the compiler itself. |
| [lipi.prain](compiler/lipi.prain) | Maps different scripts to the same commands. |
| [compiler.prain](compiler/compiler.prain) | Checks roles, names, and scopes. Builds a tree of statements and expressions. |
| [x86_64.prain](compiler/x86_64.prain) | Turns the tree into CPU instructions for arithmetic, variables, loops, printing, and errors. |
| [bytes.prain](compiler/bytes.prain) | Shares byte encoding, branch patching, number printing and Linux output with the native compiler. |
| [elf.prain](compiler/elf.prain) | Adds the executable headers so Linux can load and run the instructions. |
| [lekha.prain](compiler/lekha.prain) | Generates JavaScript for previews and Rust for the optional source output. |

Studio's compiler runs as JavaScript in a browser or Node.js. HTML and CSS provide Studio's layout. The optional Rust launcher runs this same compiler using Node.js. The generated ELF runs on x86-64 Linux, including Ubuntu under WSL. It uses Linux directly for writing output and exiting. [ELF file format](https://man7.org/linux/man-pages/man5/elf.5.html) · [Linux system calls](https://man7.org/linux/man-pages/man2/syscall.2.html)

## Rebuild Studio

Run this from the project root with Node.js installed.

```powershell
node studio/build.mjs
node --test tests/self_hosted.mjs
Start-Process .\target\prain-studio.html
```

The bootstrap file `compiler/seed.js` is generated from `compiler/mula.prain`. It compiles the Praini modules into a runnable compiler. That compiler rebuilds itself, and the Studio build checks for byte-for-byte agreement before bundling it. The test suite also verifies that the compiler can regenerate the bootstrap file.

The compiler source uses Praini core forms for text processing, including `karya` for functions, `nirdhara` for bindings, `yadi` and `anyatha` for branches, `yavat` for loops, and `phala` for returning values. JavaScript supplies primitive operations such as Unicode normalization and string indexing. The Studio editor accepts the named-role syntax below.

## Optional Rust launcher

With Cargo and Node.js on your `PATH`, the following command builds the launcher and asks Praini to emit an x86-64 Linux executable. Run it from the project root in PowerShell.

```powershell
cargo run --release -- --emit-elf examples/sum.prain -o target/sum.elf
wsl -d Ubuntu --exec ./target/sum.elf
```

The result is `5050`, the sum of the integers from 1 to 100. On x86-64 Linux, the default build uses the direct path, so you can also run `cargo run --release -- examples/sum.prain -o target/sum` followed by `./target/sum`. The direct path supports the editor language and up to 1 MiB of variable slots. The compiler's own core notation still uses the JavaScript bootstrap.

For a platform-native Windows `.exe` or other host targets, the default command uses the Rust translation and `rustc -C opt-level=3`. For example, `cargo run --release -- examples/sum.prain -o target/sum.exe` builds for Windows when launched with a Windows Rust toolchain. The default command places its output beside the source if you omit `-o`. Use `--emit-rust` to print the Rust translation. Set `RUSTC` to select a Rust compiler or `PRAINI_NODE` to select the Node.js executable.

## The language

```text
स्थापय अधिकरण उत्तर कर्म (व्यवकलय करण ८ कर्म ५०)।
दर्शय कर्म उत्तर।
```

Here `कर्म` marks the first operand and `करण` marks the second. Subtraction yields `42` even when `करण ८` appears first. For assignments, `अधिकरण` marks the variable that receives the value. Prain borrows the idea of using explicit semantic roles from Pāṇinian kāraka analysis and Rick Briggs's comparison to semantic networks. Its grammar is a small, purpose-built programming language. [Rick Briggs, *Knowledge Representation in Sanskrit and Artificial Intelligence*](https://doi.org/10.1609/aimag.v6i1.466)

```text
sthapaya adhikarana answer karma (vyavakalaya karana 8 karma 50);
darshaya karma answer;
```

| Devanagari | ASCII | Meaning |
| --- | --- | --- |
| `स्थापय` | `sthapaya` | Store a value using `karma` and `adhikarana` |
| `दर्शय` | `darshaya` | Print the value marked `karma` |
| `आवर्तय` | `avartaya` | Repeat a `{ ... }` block `karma` times |
| `योजय` | `yojaya` | Add |
| `व्यवकलय` | `vyavakalaya` | Subtract |
| `गुणय` | `gunaya` | Multiply |
| `विभज` | `vibhaja` | Divide |

Arithmetic expressions use parentheses and take exactly one `karma` (`कर्म`) and one `karana` (`करण`). Assignment takes one `karma` and one `adhikarana` (`अधिकरण`). Give the verb first, then put the named roles in either order. End a store or print statement with `;` or `।`. A `#` starts a line comment.

An integer may use digits from any supported script with an optional leading `-`. Arithmetic uses signed 64-bit integers with wrapping overflow. Division truncates toward zero and exits with an error for a zero divisor. A repeat evaluates its count once on entry and skips its body for counts of zero or less.

The first assignment to a name creates a variable in the current block. Assigning to a name visible from an enclosing block updates that variable. A new name defined inside a repeat is local to its body. Reading a name before its first assignment is a compile error.

Run `cargo test` for regression tests through the Rust API.
