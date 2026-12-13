# Praini in five minutes

Praini lets you type Sanskrit-inspired words with an English keyboard. Try a calculation in the browser, then use the native compiler to pulse a simulated output. You can do both without a physical board.

[Printable guide with graphs](../output/pdf/praini-guide.pdf) · [Technical reference](technical.md) · [Measurements](../benchmarks/README.md)

## 1. Make the computer print 42

Open [Prain Studio](../target/prain-studio.html) in your browser. If the file is missing, run `node studio/build.mjs` in the project folder first. Replace the calculator in the editor with this one line, then press **Ctrl+Enter** or select **Run preview**.

```text
darshaya karma (gunaya karma 7 karana 6);
```

Read the line from the parentheses out. `gunaya` multiplies, `karma` introduces the first value and `karana` introduces the second. `darshaya` prints the result.

Select **Devanagari** in the **Script** menu. Run it again. The spelling and digits change and the answer stays `42`.

```text
दर्शय कर्म (गुणय कर्म ७ करण ६)।
```

The editor has 11 writing options for arithmetic. It keeps names you invent, such as `total`, in their original spelling. For another experiment, reload the sample calculator. With 12 and 3 it prints 15, 9, 36 and 4. The `5050` in the [sum example](../examples/sum.prain) is the sum of 1 through 100.

**Where does it run?** Studio previews arithmetic in the browser. Its downloadable program is for x86-64 Linux. Use the terminal for the RISC-V hardware examples below.

## 2. Build once and run a virtual pin

Use PowerShell in the project folder. These commands assume Node.js on Windows and Python 3 in Ubuntu under WSL. The first command creates the compiler, checks that it can rebuild itself, and simulates all three hardware examples.

```powershell
node native/build.mjs --check
```

After that, this single command compiles and runs just [gpio.prain](../examples/gpio.prain) in the simulator. It uses a temporary output file, so you can repeat it after every edit.

```powershell
wsl -d Ubuntu --exec python3 -B native/sim.py examples/gpio.prain
```

Here is the program. `GPIO` means general-purpose input/output. Think of pin 5 as a switch you can set high or low.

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

| Word | What happens |
| --- | --- |
| `yantra rv32i` | Choose RISC-V machine instructions. |
| `nirgama` | Configure bit 5 as an output, starting low. |
| `avartaya` | Repeat the block three times. |
| `uccha` and `nicha` | Set the output high and then low. |
| `pratiksha` | Count ten loop iterations. The time per iteration depends on the processor. |

For the GPIO words you can also type `उच्च कर्म ५।` for `uccha karma 5;`. The target line can be `यन्त्र आरवी३२आई।`. See the [syntax guide and matching scripts](syntax.md).

## 3. Read the output

```text
RV32I simulation, 156 code bytes at 0x80000000
GPIO 5 HIGH
GPIO 5 LOW
GPIO 5 HIGH
GPIO 5 LOW
GPIO 5 HIGH
GPIO 5 LOW
Idle after 179 instructions, output enable 0x00000020, value 0x00000000
```

![GPIO 5 rises at instructions 25, 77 and 129. It falls at 50, 102 and 154. The simulator stops at instruction 179.](figures/gpio-trace.png)

Each high/low pair is one pulse. The horizontal axis counts executed instructions. The final `0x20` means output 5 is enabled. The final value of zero means it is low. The simulator stops when it sees the idle loop.

**Try a change.** In a copy of the program, change `avartaya karma 3` to `avartaya karma 2`. Run the command again with the copy's path. You should see two HIGH lines and two LOW lines. The same loop body runs one fewer time.

## 4. Keep the machine code

Choose an unused filename. The first command writes the binary, and the second runs those bytes without recompiling.

```powershell
wsl -d Ubuntu --exec ./target/praini examples/gpio.prain -o target/my-pulse.bin
wsl -d Ubuntu --exec python3 -B native/sim.py target/my-pulse.bin
```

If an output file already exists, choose another name or use the repeatable command in step 2. If the simulator reports a source error, check the line number, the target line and the statement endings. Configure the pin before the loop.

## 5. How does this compare with C?

For this one program, Praini built the smallest file and finished the build first. Clang compiling C with `-O2` ran the fewest instructions. All three builds made the same register changes in the same order. They reached those changes at different instruction counts.

![Three-pulse comparison of median build time, file bytes and simulated instructions for Praini and two C builds.](figures/compiler-comparison.png)

A short build lets you edit and test quickly. A small file saves target memory. A short instruction trace tells you how much code ran, but it cannot tell you how long a real pin stayed high. The [technical reference](technical.md#comparing-praini-and-c) explains the measurements and their limits.

**Next experiment.** Try [linked.prain](../examples/linked.prain) to see a pointer store the value of the pin in RAM, or [crystal.prain](../examples/crystal.prain) to see a simulated oscillator start. Both use the same command from step 2 with a different file name.
