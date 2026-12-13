"""Pair the preserved v1 and current native compiler on x86-64 Linux."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
from statistics import median, quantiles
import subprocess
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
VERSIONS = ("v1", "v2")
WARMUPS = 5
PROBES = 5


def fingerprint(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def invoke(tool, source, dest):
    """Measure launch through exit, then read CPU time before reaping."""
    args = (str(tool), str(source), "-o", str(dest))
    start = time.perf_counter_ns()
    pid = os.posix_spawn(args[0], args, {})
    try:
        os.waitid(os.P_PID, pid, os.WEXITED | os.WNOWAIT)
        elapsed = time.perf_counter_ns() - start
        cpu = int(Path(f"/proc/{pid}/schedstat").read_text().split()[0])
    finally:
        _, status = os.waitpid(pid, 0)
    if status:
        raise RuntimeError(f"{tool.name} failed with status {os.waitstatus_to_exitcode(status)}")
    return elapsed, cpu


def resident(tool, source, dest, expected):
    """Sample a separately compiled copy held alive after closing the file."""
    samples = []
    for _ in range(PROBES):
        with subprocess.Popen([tool, source, "-o", dest], env={}) as child:
            deadline = time.monotonic() + 5
            while not dest.exists() or dest.stat().st_size != len(expected):
                if child.poll() is not None or time.monotonic() > deadline:
                    raise RuntimeError("Memory probe did not finish writing")
                time.sleep(0.0001)
            time.sleep(0.001)
            lines = Path(f"/proc/{child.pid}/smaps_rollup").read_text().splitlines()
            samples.append(int(next(s for s in lines if s.startswith("Rss:")).split()[1]))
            if child.wait(timeout=5) or dest.read_bytes() != expected:
                raise RuntimeError("Memory probe changed the output")
        dest.unlink()
    return samples


def summary(samples):
    q1, middle, q3 = quantiles(samples, method="inclusive")
    return [round(t / 1e6, 6) for t in (q1, middle, q3)]


def measure(work, tools, probes, name, inputs, count):
    sources, images, times = {}, {}, {v: [] for v in VERSIONS}
    dest = work / "result"
    for v in VERSIONS:
        src = sources[v] = work / (v + ".prain")
        src.write_bytes(inputs[v])
    for iteration in range(-WARMUPS, count):
        for v in (VERSIONS if iteration % 2 == 0 else VERSIONS[::-1]):
            times_ns = invoke(tools[v], sources[v], dest)
            image = dest.read_bytes()
            if image != images.setdefault(v, image):
                raise RuntimeError(f"Non-deterministic output for {name} using {v}")
            if iteration >= 0:
                times[v].append(times_ns)
            if iteration == -WARMUPS:
                if name == "calculator":
                    if subprocess.check_output([dest], env={}) != b"15\n9\n36\n4\n":
                        raise RuntimeError("Calculator mismatch")
                elif name == "self" and image != tools[v].read_bytes():
                    raise RuntimeError(f"{v} failed to reproduce itself")
                elif name == "common_compiler":
                    rebuilt = work / "rebuilt"
                    invoke(dest, sources[v], rebuilt)
                    if rebuilt.read_bytes() != tools["v1"].read_bytes():
                        raise RuntimeError(f"{v} failed to rebuild v1 from common source")
                    rebuilt.unlink()
            dest.unlink()
    same = images["v1"] == images["v2"]
    if name not in ("self", "common_compiler", "calculator") and not same:
        raise RuntimeError(f"Changed firmware for {name}")
    result = {"identical_output": same}
    for v in VERSIONS:
        wall, cpu = zip(*times[v])
        rss = resident(probes[v], sources[v], dest, images[v])
        result[v] = {
            "input": fingerprint(inputs[v]), "output": fingerprint(images[v]),
            "wall_ms": summary(wall), "cpu_ms": summary(cpu),
            "rss_kib": median(rss), "rss_samples_kib": rss,
            "samples_ns_wall_cpu": times[v],
        }
        print(f"{name:16} {v}  {median(wall)/1e6:7.4f} ms wall  "
              f"{median(cpu)/1e6:7.4f} ms CPU  {median(rss):4} KiB RSS  {len(images[v]):6} B")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=int, default=101)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--current", type=Path, default=ROOT / "target")
    options = parser.parse_args()
    if options.runs < 3:
        parser.error("use at least three runs")
    report = {
        "utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "kernel": platform.release(), "architecture": platform.machine(),
        "cpu": next((line.split(":", 1)[1].strip() for line in Path("/proc/cpuinfo")
                     .read_text().splitlines() if line.startswith("model name")), "unknown"),
        "method": {"warmups": WARMUPS, "runs": options.runs, "order": "alternating",
                   "timings": "Q1, median, Q3 in ms. Separate unmodified processes in /tmp",
                   "cpu": "schedstat runtime before waitpid, empty environment",
                   "rss": "Median smaps_rollup KiB during a post-write delay in a separate build"},
        "compilers": {}, "cases": {},
    }
    with tempfile.TemporaryDirectory(prefix="praini-v2-", dir="/tmp") as directory:
        work = Path(directory)
        tools, probes, sources = {}, {}, {}
        for v, folder in zip(VERSIONS, (ROOT / "output/v1", options.current)):
            exe = tools[v] = work / v
            exe.write_bytes((folder / "praini").read_bytes())
            exe.chmod(0o755)
            sources[v] = (folder / "praini.prain").read_bytes()
            report["compilers"][v] = fingerprint(exe.read_bytes())
            held = work / (v + "-probe.prain")
            held.write_bytes(sources[v] + b"\navartaya karma 50000000 {}\n")
            probes[v] = work / (v + "-probe")
            invoke(exe, held, probes[v])
        cases = {n: (ROOT / "examples" / (n + ".prain")).read_bytes()
                 for n in ("automation", "pico2", "calculator", "linked")}
        cases["changes_512"] = (b"yantra rv32i;\nnirgama karma 5;\n" +
                                b"uccha karma 5;\nnicha karma 5;\n" * 256)
        cases["common_compiler"] = sources["v1"]
        for name, data in cases.items():
            report["cases"][name] = measure(work, tools, probes, name,
                                              dict.fromkeys(VERSIONS, data), options.runs)
        report["cases"]["self"] = measure(work, tools, probes, "self", sources, options.runs)
    if options.output:
        options.output.parent.mkdir(exist_ok=True, parents=True)
        options.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")


if __name__ == "__main__":
    main()
