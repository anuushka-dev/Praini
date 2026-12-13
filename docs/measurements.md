# Reading the Praini measurements

[Start here](start-here.md) · [Technical reference](technical.md) · [Printable guide](../output/pdf/praini-guide.pdf)

See the [v2 release measurements](v2.md#measured-results) for the latest native compiler comparison, including memory and CPU time.

The two earlier experiments below answer different questions. The first compares build commands for Praini and C. The second compares revisions of Praini. Use the values within each experiment when calculating differences.

## Which toolchain built the three-pulse example fastest?

The native Praini compiler produced the raw image in **0.795 ms** at the median. Clang plus LLD took **100.921 ms** at `-Oz` and **103.128 ms** at `-O2`. The test includes the cost of launching each tool, so the result describes the wait from invoking the build until the binary is written. The programs implement the same GPIO behavior using a specialized hardware language and freestanding C respectively.

![Build time, image size and executed instructions for the three-pulse workload](figures/compiler-comparison.png)

| Build | Middle 50% of build times | Median | Image | Executed instructions |
| --- | ---: | ---: | ---: | ---: |
| Praini | 0.734 to 0.861 ms | 0.795 ms | 156 B | 179 |
| C `-Oz` | 93.502 to 104.999 ms | 100.921 ms | 180 B | 202 |
| C `-O2` | 95.829 to 110.842 ms | 103.128 ms | 256 B | 172 |

- **Build time** uses a logarithmic scale to make the full range readable. A tenfold change covers the same distance anywhere on the axis. The dots mark medians. The horizontal lines show the 25th to 75th percentile.
- **Raw image size** measures the bytes loaded as instructions at `0x80000000`. Praini saves 24 bytes (13.3%) relative to `-Oz` and 100 bytes (39.1%) relative to `-O2`. The graph excludes any RAM needed for a stack.
- **Executed instructions** include the first idle jump. The `-O2` build used seven fewer instructions than Praini. Instruction count alone cannot establish elapsed time, energy use or the electrical pulse width on a board.

The three programs issued the same 11 GPIO writes, including setup, with an I/O fence after each write. Unicorn checked two starting states. Each build produced a consistent image across trials. The graph below shows the Praini run from the reset state.

![The pulse edges occur at steps 25, 50, 77, 102, 129 and 154.](figures/gpio-trace.png)

For a quick test of the supported registers and clock paths, the Praini commands express the intended operation directly. For code that needs a board startup package, existing C drivers, interrupts or linking multiple object files, this RV32I subset does not yet provide that workflow. The comparison covers one program and one host. It cannot rank the languages on larger applications.

See the [C source](../benchmarks/gpio.c), [Praini source](../examples/gpio.prain), [benchmark procedure](../benchmarks/README.md) and [99 timed samples with tool versions and hashes](../benchmarks/results.json). The reference session ran on 13 December 2026 in India, on Ubuntu under WSL2. The JSON timestamp uses UTC.

## What improved between Praini revisions?

![The median build fell from 0.815 to 0.717 ms for three pulses and from 1.970 to 1.187 ms for 512 pin changes.](figures/praini-revisions.png)

| Input | Revision | Median | Middle 50% | Image | Executed instructions |
| --- | --- | ---: | ---: | ---: | ---: |
| Three pulses | Previous | 0.815 ms | 0.742 to 0.904 ms | 192 B | 198 |
| Three pulses | Current | 0.717 ms | 0.646 to 0.810 ms | 156 B | 179 |
| 512 changes | Previous | 1.970 ms | 1.838 to 2.117 ms | 13,416 B | 3,354 |
| 512 changes | Current | 1.187 ms | 1.089 to 1.357 ms | 8,280 B | 2,070 |

The compiler labeled “Current” in the recorded test occupied 49,423 bytes on disk, down from 51,498. It allocated token tables based on source size and deferred Linux-specific work for embedded builds. For low pin numbers the emitter can encode the mask directly in an instruction such as `ori x7, x7, 32`. The paired test measures the combined effect of the changes. The later compiler with built-in Pico 2 support and expanded syntax diagnostics is a different build. Its timing is outside these measurements.

The [revision test](../tests/rv_bench.py) alternated the two executables in Ubuntu WSL on Linux temporary storage. Each had six warmups per input, followed by 201 builds of the pulse loop and 101 builds of the longer input. The longer input explicitly repeats a high/low pair 256 times in the source. Both revisions had to produce the expected transitions and deterministic images.

The median fell by 12.0% for the pulse example and 39.7% for the longer input. The middle ranges overlap for the short example. Treat the small difference cautiously. The two current pulse medians (0.717 and 0.795 ms) come from independent runs with different sample counts and tool mixes.

The [earlier run summary](data/praini-revisions.csv) preserves compiler hashes, sizes and rounded quartiles. The previous executable and individual samples from that run are unavailable. To measure the current compiler, run the following from PowerShell in the project folder. If you have a previous Linux executable, append its path as an argument to the second command to run a paired test.

```powershell
node native/build.mjs
wsl -d Ubuntu --exec python3 -B tests/rv_bench.py
```

## Regenerate the guide and figures

The [print layout](guide.py) and [chart renderer](render.py) use Python 3.10 or newer, ReportLab, the Windows Segoe UI and Consolas fonts, and Poppler's `pdftoppm` on the command path. With those installed, run `python -B docs/guide.py` from the project root. This rebuilds the PDF and five PNGs from the recorded results and the example source. It leaves measurements untouched. The renderer checks the published values so that replacing the measurement files calls attention to any text that needs updating.
