"""Check an unsigned Pico 2 RISC-V no_flash UF2 and its embedded Praini binary offline.

This checks the SDK image layout and payload identity. It does not authenticate the
executable or establish what the code will do on a board.
"""
import argparse
from pathlib import Path
import struct

# Pico SDK boot/uf2.h, hardware/regs/addressmap.h and boot/picobin.h.
SRAM, END = 0x20000000, 0x20082000
SECTOR, PAGE = 512, 256
RP2350_RISCV = 0xE48BFF5A
START, STOP = 0xFFFFDED3, 0xAB123579
RISCV_EXE = 0x11010142
HEADER = struct.Struct("<8I")


def _pages(image):
    count, remainder = divmod(len(image), SECTOR)
    if remainder or not 0 < count <= (END - SRAM) // PAGE:
        raise ValueError("Invalid UF2 size")
    pages = {}
    for at in range(0, len(image), SECTOR):
        magic, second, flags, address, size, index, total, family = HEADER.unpack_from(image, at)
        tail, = struct.unpack_from("<I", image, at + SECTOR - 4)
        if (magic, second, tail) != (0x0A324655, 0x9E5D5157, 0x0AB16F30):
            raise ValueError("Bad UF2 magic")
        # BOOTSEL infers RAM from the address. NOT_MAIN_FLASH causes it to skip the page.
        if flags != 0x2000 or family != RP2350_RISCV or size != PAGE:
            raise ValueError("Expected plain RP2350 RISC-V UF2 pages with family ID")
        if total != count or index >= count or index in pages:
            raise ValueError("Invalid UF2 block number or count")
        if address % PAGE or not SRAM <= address <= END - PAGE:
            raise ValueError("UF2 page must be aligned and entirely in RP2350 SRAM")
        start = at + HEADER.size
        pages[index] = (address, image[start:start + PAGE])
    base = pages[0][0]
    if any(addr != base + i * PAGE for i, (addr, _) in pages.items()):
        raise ValueError("UF2 pages overlap, have gaps or disagree with their indices")
    return base, b"".join(pages[i][1] for i in range(count))


def _block(words, start):
    """Decode one PICOBIN block. Sizes are in words, links are signed byte offsets."""
    if not 0 <= start < len(words) - 4 or words[start] != START:
        raise ValueError("Invalid PICOBIN block link")
    items = []
    pos = start + 1
    limit = min(len(words), start + 0x180 // 4)
    while pos + 3 <= limit:
        header = words[pos]
        tag = header & 255
        if tag == 0xFF:
            if header >> 8 != pos - start - 1 or words[pos + 2] != STOP:
                raise ValueError("Invalid PICOBIN trailer")
            delta = words[pos + 1]
            if delta % 4:
                raise ValueError("Unaligned PICOBIN link")
            if delta >= 1 << 31:
                delta -= 1 << 32
            return items, pos + 3, start + delta // 4
        size = (header >> 8) & (65535 if tag & 128 else 255)
        if not size or pos + size + 3 > limit:
            raise ValueError("Invalid PICOBIN item size")
        items.append(words[pos:pos + size])
        pos += size
    raise ValueError("Truncated PICOBIN block")


def _metadata(base, data):
    # SDK crt0 can precede IMAGE_DEF with boot code, vectors and binary info.
    words = struct.unpack(f"<{len(data) // 4}I", data)
    try:
        first = words.index(START, 0, 4096 // 4)
    except ValueError:
        raise ValueError("Missing PICOBIN block in first 4 KiB") from None
    items, end, link = _block(words, first)
    if not items or items[0] != (RISCV_EXE,):
        raise ValueError("Expected RP2350 RISC-V executable IMAGE_DEF")
    entry = vector = None
    for item in items[1:]:
        if item[0] == 0x344 and entry is None:
            _, entry, stack = item
            if stack % 16 or not SRAM < stack <= END:
                raise ValueError("Invalid initial SRAM stack pointer")
        elif item[0] == 0x203 and vector is None:
            vector = item[1]
            if vector % 4 or not base <= vector < base + len(data):
                raise ValueError("Invalid SRAM vector table")
        elif item[0] != 0x248:
            raise ValueError("Unexpected PICOBIN item in no_flash image")
    if entry is None or entry % 2 or not base <= entry < base + len(data) - 1:
        raise ValueError("Missing or invalid RISC-V entry point")
    pc = (entry - base) // 4
    if first <= pc < end:
        raise ValueError("RISC-V entry points inside IMAGE_DEF")
    # A normal no_flash block links to itself. Also allow an ignored SDK end block.
    if link != first:
        tail, stop, back = _block(words, link)
        if link < end or back != first or tail != [(0x1FE,)] or link <= pc < stop:
            raise ValueError("Invalid PICOBIN end block")


def verify_uf2(image: bytes, payload: bytes):
    """Raise ValueError unless all pages, boot metadata and payload match this build."""
    base, data = _pages(image)
    _metadata(base, data)
    start = data.find(payload)
    if not payload or start < 0 or data.find(payload, start + 1) >= 0:
        raise ValueError("Expected exactly one copy of the Praini payload in SRAM")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("uf2", type=Path)
    parser.add_argument("payload", type=Path)
    args = parser.parse_args()
    try:
        verify_uf2(args.uf2.read_bytes(), args.payload.read_bytes())
    except (OSError, ValueError) as exc:
        parser.exit(1, f"UF2 verification failed: {exc}\n")
    print("Verified RP2350 RISC-V SRAM UF2 and embedded Praini payload")
