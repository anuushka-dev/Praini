# How to write Praini

Save a plain UTF-8 file ending in `.prain`. Type the action first, then tell it what to act on. The native compiler reads the first command to choose the machine code it will write.

[Formal grammar](praini.ebnf) · [Calculator](../examples/calculator.prain) · [Automation](../examples/automation.prain) · [Pico 2](../examples/pico2.prain)

## Write your first automation script

This runs on the FE310 simulator. It turns output 2 on, waits ten loop iterations and turns it off. Then it does the same for output 3. The whole sequence runs twice.

```text
yantra rv32i;
nirgama karma 2;
nirgama karma 3;

avartaya karma 2 {
    uccha karma 2;
    pratiksha karma 10;
    nicha karma 2;
    uccha karma 3;
    pratiksha karma 10;
    nicha karma 3;
}
```

Here is [the same program in Devanagari](../examples/automation_deva.prain). Both files produce the same 268 bytes.

```text
यन्त्र आरवी३२आई।
निर्गम कर्म २।
निर्गम कर्म ३।

आवर्तय कर्म २ {
    उच्च कर्म २।
    प्रतीक्षा कर्म १०।
    नीच कर्म २।
    उच्च कर्म ३।
    प्रतीक्षा कर्म १०।
    नीच कर्म ३।
}
```

From the project root in Windows PowerShell, build the compiler once using Node.js. Use Ubuntu WSL to run it. The output path must be new.

```powershell
node native/build.mjs
wsl -d Ubuntu --exec ./target/praini examples/automation.prain -o target/signals.bin
wsl -d Ubuntu --exec python3 -B native/sim.py target/signals.bin
```

Look for `GPIO 2 HIGH`, `GPIO 2 LOW`, `GPIO 3 HIGH` and `GPIO 3 LOW` twice. There are 163 executed instructions including the first idle jump. To edit and test repeatedly without naming output files, use `wsl -d Ubuntu --exec python3 -B native/sim.py examples/automation.prain`.

## Five writing rules

1. **Choose one target per file.** Start a hardware program with `yantra`. Omit it for Linux arithmetic. Comments and blank lines can come first.
2. **Write verb, role, value.** In `uccha karma 2;`, `uccha` means set high, `karma` introduces the pin, and `2` identifies it.
3. **Finish simple commands with `;` or `।`.** Put a repeated group inside `{ }`. Leave the closing brace without a terminator. Newlines separate words and help locate errors.
4. **Use `#` for a comment.** It runs to the end of that line. For names, start with a letter or underscore and continue with letters, digits or underscores. Use the same spelling and case each time. Avoid keywords as names.
5. **Use numbers appropriate to the target.** Hardware pins and repeat counts use unsigned decimal literals. Arithmetic accepts signed decimal integers. Write addresses with decimal digits or lowercase `0x` followed by ASCII hex digits.

## What the first line selects

| First line | Output from `target/praini` | How to use it |
| --- | --- | --- |
| An arithmetic command | Linux x86-64 ELF executable | Run it on x86-64 Linux or in Ubuntu WSL |
| `yantra rv32i;` | Raw RV32I instructions at `0x80000000` | Run with `native/sim.py` |
| `yantra rv32i elf;` | RISC-V ELF32 with addresses, regions and symbols | Run with `native/sim.py` or inspect the layout |
| `yantra pico2;` | Callable RV32I function for the Pico 2 test | Embed with the [Pico SDK adapter](../hardware/pico2/README.md) |

The filename extension is a label. The target command selects the format. The Praini compiler writes machine bytes directly, with no intermediate C, Rust or assembly file. Python runs the simulator. The Pico SDK builds the surrounding USB firmware separately. Studio accepts the arithmetic language.

## Words and roles

| Roman | Devanagari | Meaning |
| --- | --- | --- |
| `karma` | `कर्म` | Value, count, pin or left operand |
| `karana` | `करण` | Right operand, word count or clock parameter |
| `adhikarana` | `अधिकरण` | Destination or placement address |
| `sthapaya` | `स्थापय` | Store a value |
| `darshaya` | `दर्शय` | Print a number in an arithmetic program |
| `avartaya` | `आवर्तय` | Repeat a block |
| `yojaya`, `vyavakalaya` | `योजय`, `व्यवकलय` | Add, subtract |
| `gunaya`, `vibhaja` | `गुणय`, `विभज` | Multiply, divide |
| `yantra` | `यन्त्र` | Choose the target |
| `nirgama` | `निर्गम` | Configure an output initially low |
| `uccha`, `nicha` | `उच्च`, `नीच` | Drive high, drive low |
| `pratiksha` | `प्रतीक्षा` | Wait for iterations or milliseconds as specified below |
| `arambha` | `आरम्भ` | Set the RISC-V ELF entry address |
| `suchaka` | `सूचक` | Declare storage or a readable register |
| `ghati` | `घटी` | Select the modeled clock |

The compiler accepts `rv32i` or `आरवी३२आई`, `elf` or `एल्फ`, `pico2` or `पिको२`, and `ms` or `मिलीसेकंड`. These transliterations are Praini spellings for technical terms. Keep `hfrosc` and `hfxosc` in ASCII. The arithmetic verbs, roles and digits have [11 script options](../compiler/lipi.prain). Hardware-specific words support Roman and Devanagari. You can mix supported forms.

## Calculate with named operands

```text
sthapaya karma 12 adhikarana a;
sthapaya karma 3 adhikarana b;
darshaya karma (vyavakalaya karana b karma a);
```

This prints `9`. Read `karma` as the left operand and `karana` as the right operand even if `karana` comes first. Every arithmetic expression uses parentheses and exactly one of each role. You can nest expressions. In an arithmetic assignment, the value and destination may also switch order.

The first assignment creates a variable. A repeat can update an outer variable. Names first created inside the block disappear at its end. The compiler evaluates the repeat count once and skips nonpositive counts. Arithmetic wraps at signed 64 bits. Division truncates toward zero and fails on zero divisors.

Compile the [four-operation calculator](../examples/calculator.prain) to print `15`, `9`, `36` and `4`.

```powershell
wsl -d Ubuntu --exec ./target/praini examples/calculator.prain -o target/calc-linux
wsl -d Ubuntu --exec ./target/calc-linux
```

The compiler itself uses additional [native core forms](../native/README.md) such as `karya` for functions, `nirdhara` for bindings, `yadi` for conditions and `phala` for return values. Keep those separate from the hardware commands and Studio arithmetic.

## Control simulated hardware

- Configure a pin with `nirgama` before driving it. Use pins 0 through 31. Configuration belongs outside loops.
- Use a literal from 1 through 2047 after `avartaya karma` or `pratiksha karma`. Delays count software loop iterations. Omit `ms`. At most 23 repeats can nest, and each backward branch must fit its instruction range.
- Place an optional `arambha` immediately after `yantra rv32i elf;`. Follow with any `suchaka` declarations, then at most one `ghati`, then executable commands.
- `ghati hfrosc karana 6;` divides the simulated internal clock by six. Divisors range from 1 to 64. `ghati hfxosc karana 64;` allows 64 readiness checks for the external crystal. Its limit ranges from 1 to 2047.

The [linked example](../examples/linked.prain) demonstrates exact memory placement. This smaller program stores `32` through a pointer.

```text
yantra rv32i elf;
arambha 0x80000100;
suchaka samples adhikarana 0x80000800 karana 2;
suchaka cursor;
sthapaya karma &samples[1] adhikarana cursor;
sthapaya karma 32 adhikarana *cursor;
```

`karana 2` reserves two 32-bit words. Indices start at zero. `&samples[1]` means the second word's address, `0x80000804`. `*cursor` accesses the word at the stored address. Hardware stores always use `karma` before `adhikarana`. Values can be unsigned 32-bit literals, references, addresses or indirect reads. There is no arithmetic expression inside a hardware store.

Up to 128 symbols share the 16 KiB target memory with the code. Fixed RAM addresses must be word-aligned, at or above the entry and below `0x80004000`. The linker rejects overlapping ranges and invalid literal indices. Automatic storage uses free space from the top down. Indirect access checks alignment and membership in any allocated RAM region. Peripheral aliases permit direct reads only. See the [memory map](technical.md).

## Compile the Pico 2 test

The current Pico 2 test has one precise shape. It uses GP2, repeats three times and reads GP3 after an initial low and after every hold. Each hold requires `ms` and a literal from 20 through 1000. The stock firmware uses 250 ms for each hold.

```text
yantra pico2;
nirgama karma 2;
avartaya karma 3 {
    uccha karma 2;
    pratiksha karma 250 ms;
    nicha karma 2;
    pratiksha karma 250 ms;
}
```

Compile the [Devanagari version](../examples/pico2_deva.prain) and compare it with the function embedded in the test kit.

```powershell
wsl -d Ubuntu --exec ./target/praini examples/pico2_deva.prain -o target/pico-function.bin
wsl -d Ubuntu --exec cmp target/pico-function.bin output/pico2/pulse.bin
```

Silent `cmp` with exit code zero means the files match. The 224-byte function requires a callback and a sample buffer. Use only the [packaged UF2](../output/pico2/praini-pico2-ram.uf2) on the specified board. Changing a hold changes the function. The independent assembly reference and firmware package must also be updated before testing a changed image on hardware.

## Diagnose a rejected script

| Problem | Fix |
| --- | --- |
| `expected karma` | Add `karma` before the main argument. |
| `expected karana` | Use exactly one `karma` and one `karana` for arithmetic. |
| `unclosed repeat block` | Close the block with `}`. |
| `use nirgama before driving GPIO` | Configure that pin first, outside the loop. |
| `rv32i delays use iterations` | Remove `ms` for the simulator. Use the Pico 2 profile for the SDK delay. |
| Existing output path | Pick a fresh path. Praini protects existing files. |

Run `node native/build.mjs --check` to rebuild the compiler and test the syntax, byte identity and simulated behavior.
