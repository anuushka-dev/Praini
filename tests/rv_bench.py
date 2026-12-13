"""Time complete verified, native source-to-image builds on Linux."""
from pathlib import Path
import shutil
import statistics
import subprocess
import sys
import tempfile
import time

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "native"))
from sim import simulate, trace


def measure(work, programs, name, source, pulses, count):
    src = work / "sample.prain"
    src.write_text(source, encoding="utf8")
    dest = work / "sample.bin"
    samples = {tool: [] for tool in programs}
    outputs = {}
    for trial in range(-6, count):
        for tool in (programs if trial % 2 else reversed(programs)):
            cmd = [tool, src, "-o", dest]
            start = time.perf_counter_ns()
            subprocess.run(cmd, cwd=work, env={}, check=True)
            ms = (time.perf_counter_ns() - start) / 1e6
            image = dest.read_bytes()
            dest.unlink()
            if image != outputs.setdefault(tool, image):
                raise RuntimeError("Non-deterministic image")
            if trial >= 0:
                samples[tool].append(ms)
    print(name, count, "builds per compiler")
    for tool, times in samples.items():
        image = outputs[tool]
        _, writes, steps = simulate(image)
        if list(trace(writes)) != ["GPIO 5 HIGH", "GPIO 5 LOW"] * pulses:
            raise RuntimeError("Incorrect GPIO output")
        print(f"{tool.name}: {len(image)} B, {steps} instructions, "
              f"median {statistics.median(times):.3f} ms, "
              f"quartiles {[round(v, 3) for v in statistics.quantiles(times)]}")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="praini-bench-") as temp:
        work = Path(temp)
        tools = []
        for i, path in enumerate([root / "target/praini", *map(Path, sys.argv[1:])]):
            exe = work / ("current" if not i else "comparison-" + str(i))
            shutil.copyfile(path, exe)
            exe.chmod(0o755)
            tools.append(exe)
        measure(work, tools, "Pulse example", (root / "examples/gpio.prain").read_text(encoding="utf8"), 3, 201)
        many = "yantra rv32i;\nnirgama karma 5;\n" + "uccha karma 5;\nnicha karma 5;\n" * 256
        measure(work, tools, "512 explicit pin changes", many, 256, 101)
