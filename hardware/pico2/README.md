# Three pulses on a Raspberry Pi Pico 2

**Status.** The RAM image was built and checked offline. The GPIO function ran in an emulator. A physical test and USB capture are still pending.

Use a **non-wireless Raspberry Pi Pico 2 with headers**, a USB data cable, a breadboard and one 1 kΩ resistor. This test targets the RP2350A RISC-V core. It assumes a stock board with RISC-V enabled, no other circuits attached, and power from USB alone. The Pico 2 W routes its LED differently. The original Pico uses a different chip.

[RAM image](../../output/pico2/praini-pico2-ram.uf2) · [Build hashes](../../output/pico2/build.json) · [Praini program](../../examples/pico2.prain) · [Official pinout](https://datasheets.raspberrypi.com/pico/Pico-2-Pinout.pdf)

## Run the test on Windows

You can use the supplied image without a compiler or WSL. Open PowerShell in the project root or the extracted kit folder. Keep the folders together so the checker can find `pulse.bin`.

1. **Wire it with USB unplugged.** Face the components up with the USB connector at the top. Put the resistor between the fourth and fifth header pins down the left side, GP2 and GP3. On a breadboard use separate rows. Leave all power pins and test points free. The [Pico 2 datasheet](https://datasheets.raspberrypi.com/pico/pico-2-datasheet.pdf#page=5) shows the header orientation and the internal LED on GP25.
2. **Check the file.** Run the commands below with Python 3. The verifier checks the RAM addresses, boot metadata and embedded Praini bytes. The hash in `output/pico2/build.json` identifies the supplied file. Use `Get-FileHash output/pico2/praini-pico2-ram.uf2` to compare it. The last command installs the Python serial library if you need it.

```powershell
python -B hardware/pico2/verify_uf2.py output/pico2/praini-pico2-ram.uf2 output/pico2/pulse.bin
python -m pip install pyserial==3.5
```

![Pico 2 header viewed from above. A 1 kΩ resistor connects pin 4 GP2 to pin 5 GP3.](wiring.png)

3. **Start the RAM program.** Hold BOOTSEL as you plug in the Pico 2 with the data cable. Release it when the USB drive appears. Copy only `output/pico2/praini-pico2-ram.uf2` to that drive. The drive should disappear as the board starts. Look for three LED pulses. The image uses RAM and leaves the old flash program in place. Power cycling ends the test. Unplug the board before removing the resistor or changing connections. See [Raspberry Pi's BOOTSEL instructions](https://www.raspberrypi.com/documentation/microcontrollers/pico-series.html) and [SDK binary types](https://datasheets.raspberrypi.com/pico/raspberry-pi-pico-c-sdk.pdf#page=637).
4. **Read the real input.** Find the new USB serial port. Replace `COM5` below with that port. Close other serial monitors first. The checker only opens the port you specify.

```powershell
python -m serial.tools.list_ports -v
python -B hardware/pico2/capture.py --port COM5
```

The request triggers a fresh run. The checker expects **`0101010`**, an initial low followed by three high/low pairs. It also checks a fresh random challenge and a build-time hash identifying the Praini function. A pass requires all three. Each run writes a new JSON log under `output/pico2` containing the time, board ID, reported elapsed microseconds, readings and verdict. The board ID uniquely identifies the chip. Redact it before sharing logs publicly.

**Optional control.** To confirm the measurement depends on the wire, unplug USB, remove the resistor and repeat steps 3 and 4. With the input pulled down the expected result is a failed GPIO check with `0000000`. Reconnect the resistor with power off and repeat the positive test. Keep both logs. The onboard LED alone cannot establish that GP3 saw a signal.

| Symptom | What to check |
| --- | --- |
| No USB drive | Check BOOTSEL and use a data-capable cable. |
| No serial port after copying | Confirm the board is a Pico 2, the file ends in `.uf2` and the boot drive disappeared. |
| GPIO check fails | Unplug USB. Check pin numbers, contact with the breadboard and the resistor. A constant low can mean an open connection. A constant high needs inspection. |
| Timeout, hash or challenge failure | Confirm the selected port and reload the matching UF2. An old serial line or different firmware cannot pass the check. |

## What runs where

The native compiler includes the [Pico 2 backend](../../native/pico2.prain) written in Praini. It directly translates [pico2.prain](../../examples/pico2.prain) or [the Devanagari version](../../examples/pico2_deva.prain) into one 224-byte RV32I function. This first board profile accepts a fixed three-pulse sequence on GP2 with a 20–1,000 ms hold for each level. The stock independent reference uses 250 ms for each hold. Write the unit as `ms` or `मिलीसेकंड`. The original `yantra rv32i;` example uses delay iterations and the SiFive simulator's register map. Its raw binary is incompatible with Pico 2.

To compile just the function from the project root, use a new output filename. The board needs the packaged UF2 to boot.

```powershell
node native/build.mjs
wsl -d Ubuntu --exec ./target/praini examples/pico2.prain -o target/board-pulse.bin
wsl -d Ubuntu --exec cmp target/board-pulse.bin output/pico2/pulse.bin
```

The [C adapter](main.c) uses Raspberry Pi's SDK for startup, pin configuration, timing and USB. The [assembly wrapper](pulse.S.in) embeds Praini's machine code unchanged. The function uses the [RP2350 SIO registers](https://github.com/raspberrypi/pico-sdk/blob/2.3.1/src/rp2350/hardware_regs/include/hardware/regs/sio.h) directly.

| Operation | Address or value |
| --- | --- |
| Set or clear GP2 and the GP25 LED together | Write mask `0x02000004` to `0xD0000018` or `0xD0000020` |
| Sample the separate GP3 input | Read bit 3 of `0xD0000004` after each hold |
| Initial low, then three pulses | 20 ms + six requested 250 ms holds, nominally 1.52 seconds |
| Supplied image | 149 pages in `0x20000000` through `0x200094FF`, including SDK code and padding |
| Boot entry and initial stack pointer | `0x20000250` and `0x20082000` |

The 76,288-byte UF2 is a transfer container. It carries 38,144 bytes of RAM pages. The reported elapsed time covers the function, SDK waits and any interruptions. The checker samples levels and records the firmware's timer reading. Exact edge timing, voltage and oscillator accuracy need independent instruments. The nonce and build hash help detect stale responses and mismatched files. They provide no cryptographic attestation.

## Rebuild from the full project

The prebuilt kit is sufficient for the bench. For the full development checks run `node native/build.mjs --pico2`. The flag also stages a restricted compiler source for `tests/pico2_source.py`. Both normal compilation and firmware packaging use the standard compiler. The project uses [Pico SDK 2.3.1](https://github.com/raspberrypi/pico-sdk/tree/2.3.1) with its pinned TinyUSB submodule, RISC-V GCC 16.1.0, [picotool 2.3.1](https://github.com/raspberrypi/picotool/tree/2.3.1), CMake, Ninja and Python 3 on x86-64 Linux. Set `PICO_SDK_PATH` and `PICO_TOOLCHAIN_PATH` and put the tool directories on `PATH`. The default binary prefix is `riscv32-pico-elf-`. The script accepts `PRAIN_RISCV_PREFIX`, `picotool_DIR` and `pioasm_DIR` for other installations.

Run these commands from the project root in Ubuntu WSL or Linux. The build uses temporary Linux storage, compares with [GNU assembly](../../tests/pico2.S), sets `PICO_NO_FLASH=1` and checks the UF2 before placing it in `output/pico2`. A changed pulse program must also agree with the independent reference. The last test uses the optional Python package `unicorn==2.1.4`.

```sh
python3 -B hardware/pico2/build.py
python3 -B tests/pico2_source.py
python3 -B tests/pico2_uf2.py
python3 -B tests/pico2_capture.py
python3 -B tests/pico2_pulse.py
```

The automated checks cover compiler diagnostics, Roman and Devanagari byte identity, malformed UF2 pages, mock serial responses and the Praini function under connected, disconnected and stuck-high input models. The emulator substitutes the SDK delay callback. These tests do not exercise physical USB, the boot ROM or a real circuit.
