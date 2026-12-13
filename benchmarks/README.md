# Reproduce the GPIO comparison

[Praini](../examples/gpio.prain) and [C](gpio.c) configure simulated GPIO pin 5, pulse it three times and enter an idle loop. Each high and low phase uses a delay count of ten. The C version uses volatile register accesses, inline RISC-V fences and an empty assembly constraint to keep the delay loop. A delay count specifies iterations. Pulse duration depends on the generated instructions and target hardware.

## Run from the project root

Use x86-64 Linux or Ubuntu under WSL2 with Node.js for the initial build, Python 3.10 or newer, the Unicorn Python module with RISC-V support, and Clang and LLD with RV32I support. The [recorded run](results.json) used Python 3.14.4, Unicorn 2.1.4 and LLVM 21.1.8. The commands `clang` and `ld.lld` must resolve to the intended Linux toolchain.

```sh
node native/build.mjs
python3 -B benchmarks/compare.py
```

From PowerShell with the dependencies in Ubuntu, use the same Node.js command followed by `wsl -d Ubuntu --exec python3 -B benchmarks/compare.py`. If Ubuntu provides only versioned LLVM tools, put the directory containing both unversioned executables first on the Linux `PATH`, for example `/usr/lib/llvm-21/bin`.

The script writes `benchmarks/local-results.json` by default. Choose a different file with `--output`. If `target/gpio.bin` exists, the script requires it to match a fresh build byte for byte. Move an older image aside before testing a changed compiler or example.

## What the numbers mean

| Measurement | Procedure |
| --- | --- |
| Build time | Copy the inputs and native Praini executable to Linux temporary storage. Build a reference image, then run three warmups and 33 timed builds per configuration, one at a time, rotating which goes first. Report the median and the 25th and 75th percentiles in milliseconds using Python's exclusive quartiles. |
| Image bytes | Count the raw RV32I bytes loaded at `0x80000000`. Each trial must match its reference image exactly. The separate `compiler_bytes` field measures the Linux host executable. |
| Instructions | Use Unicorn to count executed instructions until the idle loop, then include the first idle jump. Loops count on every iteration. This metric does not measure CPU cycles. |
| Register writes | For both zeroed and preset registers, check all 11 writes in order, including the other pins' bits. Require a `fence iorw, iorw` immediately after each write. Stack writes are excluded. |

Timing starts before launching each new process and ends when it exits after writing the image. Praini emits raw code directly. Clang compiles freestanding C and starts LLD to produce the raw image. The initial compiler bootstrap, output deletion, verification and simulation are outside the timer. Tool startup and linking can dominate such a small workload.

[results.json](results.json) includes command lines, input and image SHA-256 hashes, every timed sample and both verified traces. Each trace entry is a pair of decimal numbers giving the byte offset from `0x10012000` and the 32-bit value written. The instruction positions of the writes are in `write_steps`. This comparison covers a single simulated GPIO example. It cannot predict physical board timing or performance on larger programs.
