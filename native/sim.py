"""Bounded interpreter for the RV32I instructions emitted by Praini."""
import sys
import struct
import argparse
import subprocess
import tempfile
from pathlib import Path

if __package__:
    from .prci import PRCI, Clock
else:
    from prci import PRCI, Clock

BASE = 0x80000000
GPIO = 0x10012000
ENABLE, VALUE, IOF, INVERT = 8, 12, 56, 64
MASK = 0xFFFFFFFF


def load(image):
    """Load a raw image or a statically linked RV32I ELF into FE310 DTIM."""
    if not image.startswith(b"\x7fELF"):
        if not image or len(image) > 16384 or len(image) % 4:
            raise ValueError("Expected a word-aligned RV32I image up to 16 KiB")
        # A Pico 2 payload is an ABI function, not a standalone FE310 image.
        if image.startswith(bytes.fromhex("13 01 01 ff 23 26 11 00")) and image.endswith(b"\x67\x80\0\0"):
            raise ValueError("Pico 2 function requires the board harness. Use yantra rv32i for this simulator")
        return BASE, image, [(BASE + len(image), BASE + 16384)]
    if len(image) < 52 or image[4:7] != bytes([1, 1, 1]):
        raise ValueError("Expected a Praini RV32I ELF32 file")
    kind, arch, ver, entry, ph, _, flags, size, stride, count = struct.unpack_from("<HHIIIIIHHH", image, 16)
    if (kind, arch, ver, flags, size, stride) != (2, 243, 1, 0, 52, 32) or not 1 <= count <= 129:
        raise ValueError("Unsupported RV32I ELF header")
    if ph < size or ph + stride * count > len(image):
        raise ValueError("Truncated program header table")
    previous = BASE
    regions = []
    for index in range(count):
        tag, off, addr, phys, file_size, memory, perm, align = struct.unpack_from("<8I", image, ph + index * stride)
        if (tag != 1 or addr != phys or addr < previous or addr + memory > BASE + 16384
                or not memory or (addr | off | memory) % 4 or align != 4 or off + file_size > len(image)):
            raise ValueError("Invalid or overlapping DTIM segment")
        previous = addr + memory
        if index == 0:
            if perm != 5 or addr != entry or file_size != memory or off < ph + count * stride:
                raise ValueError("Invalid code segment or entry")
            code = image[off:off + file_size]
        elif perm == 6 and not file_size:
            regions.append((addr, previous))
        else:
            raise ValueError("Expected zero-initialized data")
    return entry, code, regions


def simulate(image, initial=None, budget=1_000_000, *, ram=None, clock=None):
    """Return final GPIO registers, MMIO writes, and instruction count."""
    entry, image, regions = load(image)
    if ram is None:
        ram = {}
    else:
        ram.clear()
    if clock is None:
        clock = Clock()
    io = dict.fromkeys((ENABLE, VALUE, IOF, INVERT), 0)
    if initial:
        io.update(initial)
    writes = []
    x = [0] * 32
    pc = entry
    for step in range(1, budget + 1):
        pos = pc - entry
        if pos % 4 or not 0 <= pos < len(image):
            raise ValueError(f"Invalid PC {pc:#x}")
        word = int.from_bytes(image[pos:pos + 4], "little")
        opcode = word & 127
        rd, funct, rs, rt = word >> 7 & 31, word >> 12 & 7, word >> 15 & 31, word >> 20 & 31
        imm = (word >> 20) - ((word >> 31) << 12)
        dest, following = None, pc + 4
        if opcode == 0x37:  # LUI
            dest = word & 0xFFFFF000
        elif opcode == 0x13 and funct == 0:
            dest = x[rs] + imm
        elif opcode == 0x13 and funct == 1 and word >> 25 == 0:
            dest = x[rs] << rt
        elif opcode == 0x13 and funct == 4:
            dest = x[rs] ^ imm
        elif opcode == 0x13 and funct in (6, 7):
            dest = x[rs] | imm if funct == 6 else x[rs] & imm
        elif opcode == 0x33 and funct in (6, 7) and word >> 25 == 0:
            dest = x[rs] | x[rt] if funct == 6 else x[rs] & x[rt]
        elif opcode in (0x03, 0x23) and funct == 2:
            offset = imm if opcode == 0x03 else (imm & ~31) | rd
            address = (x[rs] + offset) & MASK
            reg = address - GPIO
            if address % 4:
                raise ValueError(f"Unaligned word access {address:#x}")
            if PRCI <= address < PRCI + 16:
                if opcode == 0x03:
                    dest = clock.read(address - PRCI)
                else:
                    clock.write(address - PRCI, x[rt])
            elif reg in (ENABLE, VALUE, IOF, INVERT):
                if opcode == 0x03:
                    dest = io[reg]
                else:
                    io[reg] = x[rt]
                    writes.append((reg, io[reg]))
            elif any(start <= address < stop for start, stop in regions):
                if opcode == 0x03:
                    dest = ram.get(address, 0)
                else:
                    ram[address] = x[rt]
            else:
                raise ValueError(f"Invalid memory access {address:#x}")
        elif opcode == 0x63 and funct in (0, 1, 4, 6):
            offset = ((word >> 7 & 1) << 11) | ((word >> 25 & 63) << 5) | (rd & 30)
            a, b = x[rs], x[rt]
            if ((funct == 0 and a == b) or (funct == 1 and a != b)
                    or (funct == 4 and (a ^ 0x80000000) < (b ^ 0x80000000))
                    or (funct == 6 and a < b)):
                following = pc + offset - ((word >> 31) << 12)
        elif word == 0x0FF0000F:  # FENCE iorw,iorw, synchronous MMIO
            pass
        elif word == 0x6F:
            if pos + 4 != len(image):
                raise ValueError("HFXOSC startup timeout, CPU parked on HFROSC")
            return io, writes, step
        elif opcode == 0x6F:
            disp = ((word >> 21 & 1023) << 1) | ((word >> 20 & 1) << 11) | (word & 0xff000)
            dest, following = pc + 4, pc + disp - ((word >> 31) << 20)
        elif opcode == 0x67 and funct == 0:
            dest, following = pc + 4, (x[rs] + imm) & 0xfffffffe
        elif word == 0x00100073:
            raise ValueError(f"Pointer trap at {pc:#x}, invalid address {x[6]:#x}")
        else:
            raise ValueError(f"Unsupported instruction {word:#010x} at {pc:#x}")
        if dest is not None and rd:
            x[rd] = dest & MASK
        pc = following
    raise ValueError("Simulation instruction budget exceeded")


def trace(writes):
    enabled = value = iof = invert = 0
    for reg, data in writes:
        previous = (value ^ invert) & enabled & ~iof
        if reg == ENABLE:
            enabled = data
        elif reg == VALUE:
            value = data
        elif reg == IOF:
            iof = data
        elif reg == INVERT:
            invert = data
        current = (value ^ invert) & enabled & ~iof
        for pin in range(32):
            bit = 1 << pin
            if (previous ^ current) & bit:
                yield f"GPIO {pin} {'HIGH' if current & bit else 'LOW'}"


def read_image(source):
    if source.suffix != ".prain":
        return source.read_bytes()
    compiler = Path(__file__).resolve().parents[1] / "target/praini"
    if not compiler.exists():
        raise ValueError("Run node native/build.mjs once to create the native compiler")
    with tempfile.TemporaryDirectory(prefix="praini-rv32i-") as folder:
        output = Path(folder) / "image.bin"
        result = subprocess.run([compiler, source, "-o", output], timeout=10)
        if result.returncode:
            raise ValueError("Compilation failed")
        image = output.read_bytes()
        if image.startswith(b"\x7fELF\x02"):
            raise ValueError("For GPIO simulation start the source with 'yantra rv32i;'")
        return image


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Simulate Praini RV32I source, raw code or ELF32")
    parser.add_argument("source", type=Path)
    parser.add_argument("--no-crystal", action="store_true", help="simulate HFXOSC failing to start")
    args = parser.parse_args()
    try:
        image = read_image(args.source)
        entry, code, regions = load(image)
        ram = {}
        clock = Clock(None if args.no_crystal else 1)
        state, writes, count = simulate(image, ram=ram, clock=clock)
        print(f"RV32I simulation, {len(code)} code bytes at {entry:#x}")
        if image.startswith(b"\x7fELF"):
            for start, end in regions:
                print(f"RAM {start:#010x}..{end - 1:#010x} ({end - start} bytes)")
        if clock.writes:
            print(f"Clock {clock.source.upper()} / {clock.divisor}, nominal {clock.hz / 1e6:g} MHz")
        for address, value in sorted(ram.items()):
            print(f"[{address:#010x}] = {value:#010x}")
        for event in trace(writes):
            print(event)
        print(f"Idle after {count} instructions, output enable {state[ENABLE]:#010x}, value {state[VALUE]:#010x}")
    except (OSError, ValueError, subprocess.TimeoutExpired) as error:
        sys.exit(str(error))
