"""Measure native Praini and Clang/LLD building the same simulated RV32I workload."""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import platform
import shutil
from statistics import quantiles
import subprocess
import tempfile
from time import perf_counter_ns

import unicorn
from unicorn.riscv_const import UC_RISCV_REG_PC, UC_RISCV_REG_SP

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BASE, GPIO = 0x80000000, 0x10012000
WARMUPS, SAMPLES = 3, 33
COMMON = [
    "clang", "--target=riscv32-unknown-elf", "-march=rv32i", "-mabi=ilp32",
    "-ffreestanding", "-nostdlib", "-fuse-ld=lld",
    "-Wl,-Ttext=0x80000000,--oformat=binary,-e,_start", "input.c",
]
COMMANDS = {
    "Praini": ["./praini", "input.prain"],
    "C-Oz": [*COMMON, "-Oz"],
    "C-O2": [*COMMON, "-O2"],
}
INITIAL = {
    "reset": dict.fromkeys((8, 12, 56, 64), 0),
    "preset": {8: 0xffffffff, 12: 0xaaaa5555, 56: 0xffffffff, 64: 0x99999999},
}


def expected(initial):
    """Calculate all writes from the GPIO specification independently of either compiler."""
    state = initial.copy()
    writes = []
    actions = [(8, 0), (56, 0), (64, 0), (12, 0), (8, 1)] + [(12, 1), (12, 0)] * 3
    for offset, high in actions:
        state[offset] = (state[offset] & ~32) | (high << 5)
        writes.append([offset, state[offset]])
    return writes


def execute(image, initial):
    cpu = unicorn.Uc(unicorn.UC_ARCH_RISCV, unicorn.UC_MODE_RISCV32)
    cpu.mem_map(BASE, 16384)
    cpu.reg_write(UC_RISCV_REG_SP, BASE + 16384)
    cpu.mem_map(GPIO, 4096)
    cpu.mem_write(BASE, image)
    for offset, value in initial.items():
        cpu.mem_write(GPIO + offset, value.to_bytes(4, "little"))
    ops, stores, positions = [], [], []

    def record(cpu, address, size, context):
        if size != 4 or not BASE <= address < BASE + len(image):
            raise RuntimeError("Expected RV32I instructions in the program area")
        ops.append(address - BASE)

    def write(cpu, access, address, size, value, context):
        if BASE + len(image) <= address and address + size <= BASE + 16384:
            return  # Stack traffic is separate from the device register trace.
        if size != 4 or address - GPIO not in initial:
            raise RuntimeError("Unexpected MMIO access")
        stores.append([address - GPIO, value & 0xffffffff])
        positions.append(len(ops))

    cpu.hook_add(unicorn.UC_HOOK_CODE, record)
    cpu.hook_add(unicorn.UC_HOOK_MEM_WRITE, write)
    jumps = [i for i in range(0, len(image), 4) if image[i:i+4] == bytes.fromhex("6f000000")]
    if len(jumps) != 1:
        raise RuntimeError("Expected one terminal JAL x0,0")
    idle = BASE + jumps[0]
    cpu.emu_start(BASE, idle, count=1000)
    if cpu.reg_read(UC_RISCV_REG_PC) != idle:
        raise RuntimeError("Program did not reach idle")
    fences = [i for i, pc in enumerate(ops, 1) if image[pc:pc+4] == bytes.fromhex("0f00f00f")]
    if stores != expected(initial) or fences != [n + 1 for n in positions]:
        raise RuntimeError("GPIO values, order or fences differ")
    # The simulator stops at the idle loop. Count its first known jump as well.
    return stores, positions, len(ops) + 1, len(fences)


def build(work, name):
    out = work / (name + ".bin")
    out.unlink(missing_ok=True)
    command = COMMANDS[name] + ["-o", out.name]
    start = perf_counter_ns()
    subprocess.run(command, cwd=work, check=True)
    elapsed_ms = (perf_counter_ns() - start) / 1e6
    return out.read_bytes(), elapsed_ms


def run(work):
    definitions = {"praini": ROOT / "target/praini", "input.prain": ROOT / "examples/gpio.prain",
                   "input.c": HERE / "gpio.c"}
    for dest, path in definitions.items():
        shutil.copyfile(path, work / dest)
    (work / "praini").chmod(0o755)
    refs, results = {}, {}
    for name in COMMANDS:
        image, _ = build(work, name)
        if name == "Praini" and (ROOT / "target/gpio.bin").exists():
            if image != (ROOT / "target/gpio.bin").read_bytes():
                raise RuntimeError("Regenerate target/gpio.bin for the current compiler and example")
        refs[name] = image
        entries = [execute(image, initial) for initial in INITIAL.values()]
        if entries[0][1:] != entries[1][1:]:
            raise RuntimeError("Execution varies with initial GPIO state")
        stores, positions, steps, fences = entries[0]
        results[name] = dict(image_bytes=len(image), instructions=steps, writes=len(stores),
                             fences=fences, write_steps=positions, sha256=sha256(image).hexdigest(),
                             command=COMMANDS[name] + ["-o", name + ".bin"], samples_ms=[])
    names = list(COMMANDS)
    for trial in range(-WARMUPS, SAMPLES):
        pivot = trial % len(names)
        for name in names[pivot:] + names[:pivot]:
            image, ms = build(work, name)
            if image != refs[name]:
                raise RuntimeError(f"Non-deterministic image from {name}")
            if trial >= 0:
                results[name]["samples_ms"].append(ms)
    for name, data in results.items():
        q1, median, q3 = quantiles(data["samples_ms"], n=4, method="exclusive")
        data.update(q1_ms=round(q1, 6), median_ms=round(median, 6), q3_ms=round(q3, 6))
        print(name, data["image_bytes"], "bytes,", data["instructions"], "instructions,",
              data["writes"], "writes,", data["fences"], "fences, Q1/median/Q3 ms", q1, median, q3)
    cpuinfo = Path("/proc/cpuinfo").read_text().splitlines()
    version = lambda tool: subprocess.check_output([tool, "--version"], text=True).splitlines()[0]
    return {
        "measured_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "environment": {
            "cpu": next(s.split(":", 1)[1].strip() for s in cpuinfo if s.startswith("model name")),
            "os": platform.freedesktop_os_release()["PRETTY_NAME"],
            "kernel": platform.release(), "arch": platform.machine(), "python": platform.python_version(),
            "clang": version("clang"), "lld": version("ld.lld"), "unicorn": unicorn.__version__,
        },
        "compiler_bytes": definitions["praini"].stat().st_size,
        "input_sha256": {name: sha256(path.read_bytes()).hexdigest() for name, path in definitions.items()},
        "method": {"warmups": WARMUPS, "samples_per_build": SAMPLES, "order": "rotating, serial",
                   "quartiles": "exclusive", "clock": "perf_counter_ns",
                   "timed": "Fresh process, read source, compile, link if required, write raw image"},
        "gpio": {"base": hex(GPIO), "pin": 5, "pulses": 3, "loops_per_delay": 10,
                 "verified_writes_offset_value": {key: expected(state) for key, state in INITIAL.items()},
                 "initial": INITIAL},
        "results": results,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=HERE / "local-results.json")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="praini-gpio-") as folder:
        report = run(Path(folder))
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
