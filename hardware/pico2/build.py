"""Build the stock board test on Linux or WSL without accessing a device."""
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from verify_uf2 import verify_uf2

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "output/pico2"
SOURCE = ROOT / "examples/pico2.prain"
COMPILER = ROOT / "target/praini"


def run(*args, **kwargs):
    return subprocess.run(args, check=True, **kwargs)


def compile_payload(work):
    payload = work / "pulse.bin"
    run(COMPILER, SOURCE, "-o", payload)
    return payload


def reference(work, payload):
    # Resolve the local loop branch before comparing raw bytes.
    prefix = os.environ.get("PRAIN_RISCV_PREFIX", "riscv32-pico-elf-")
    run(prefix+"as", "-march=rv32i", "-mabi=ilp32", ROOT / "tests/pico2.S", "-o", work/"ref.o")
    run(prefix+"ld", "-m", "elf32lriscv", "--no-relax", "-Ttext=0", "-e", "praini_pulse",
        work/"ref.o", "-o", work/"ref.elf")
    run(prefix+"objcopy", "-O", "binary", "-j", ".text", work/"ref.elf", work/"ref.bin")
    if (work/"ref.bin").read_bytes() != payload.read_bytes():
        raise ValueError("Mismatch with tests/pico2.S. Review the pulse program and independent reference.")
    print("Praini matches the independent RV32I assembly.", flush=True)


def main():
    if not COMPILER.exists():
        raise SystemExit("First run node native/build.mjs from the project root.")
    if not os.environ.get("PICO_SDK_PATH"):
        raise SystemExit("Set PICO_SDK_PATH to the Pico SDK with its TinyUSB submodule.")
    with tempfile.TemporaryDirectory(prefix="praini-pico2-") as tmp:
        work = Path(tmp)
        payload = compile_payload(work)
        reference(work, payload)
        # Keep SDK, Ninja and assembler inputs on the Linux filesystem.
        src, build = work/"app", work/"build"
        src.mkdir()
        for name in ("CMakeLists.txt", "main.c", "pulse.S.in"):
            shutil.copyfile(HERE/name, src/name)
        options = [f"-D{key}={os.environ[key]}" for key in ("picotool_DIR", "pioasm_DIR")
                   if key in os.environ]
        run("cmake", "-S", src, "-B", build, "-G", "Ninja", "-DCMAKE_BUILD_TYPE=Release",
            "-DPICO_BOARD=pico2", "-DPICO_PLATFORM=rp2350-riscv", "-DPICO_NO_FLASH=1",
            f"-DPULSE_FILE={payload}", *options)
        run("cmake", "--build", build, "-j4")
        uf2 = build / "praini_pico2.uf2"
        image, code = uf2.read_bytes(), payload.read_bytes()
        verify_uf2(image, code)
        run("picotool", "info", "-a", uf2)
        OUT.mkdir(exist_ok=True, parents=True)
        manifest = {"board": "pico2", "platform": "rp2350-riscv", "storage": "SRAM",
                    "check": "offline assembly and UF2 checks only", "files": {}}
        for target, data in [("pulse.bin", code), ("praini-pico2-ram.uf2", image)]:
            (OUT / target).write_bytes(data)
            manifest["files"][target] = dict(bytes=len(data), sha256=sha256(data).hexdigest())
        (OUT / "build.json").write_text(json.dumps(manifest, indent=2)+"\n", encoding="utf8")
        print("Verified offline. Hardware test pending.", OUT)


if __name__ == "__main__":
    main()
