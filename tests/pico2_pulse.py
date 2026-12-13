"""Exercise the actual Praini function in Unicorn with a tiny SIO and SDK model."""
from pathlib import Path
import struct
import sys
import unittest

import unicorn as uc
from unicorn import riscv_const as rv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from hardware.pico2.verify_uf2 import verify_uf2, _pages

SIO, SRAM = 0xD0000000, 0x20000000
STACK, DATA, WAIT, DONE = (SRAM + n for n in (0x40000, 0x42000, 0x43000, 0x44000))
OUT = ROOT / "output/pico2"


class Pulse(unittest.TestCase):
    def execute(self, wiring):
        code = (OUT/"pulse.bin").read_bytes()
        image = (OUT/"praini-pico2-ram.uf2").read_bytes()
        verify_uf2(image, code)
        base, ram = _pages(image)
        entry = base + ram.index(code)
        cpu = uc.Uc(uc.UC_ARCH_RISCV, uc.UC_MODE_RISCV32)
        cpu.mem_map(SRAM, 0x82000)
        cpu.mem_map(SIO, 4096)
        cpu.mem_write(base, ram)
        cpu.mem_write(WAIT, bytes.fromhex("67 80 00 00"))  # Return from SDK sleep_ms.
        cpu.mem_write(DATA - 4, b"\xCC" * 36)
        saved = {rv.UC_RISCV_REG_SP: STACK, rv.UC_RISCV_REG_S0: 123, rv.UC_RISCV_REG_S1: 456,
                 rv.UC_RISCV_REG_S2: 789, rv.UC_RISCV_REG_RA: DONE}
        for reg, val in saved.items():
            cpu.reg_write(reg, val)
        cpu.reg_write(rv.UC_RISCV_REG_A0, WAIT)
        cpu.reg_write(rv.UC_RISCV_REG_A1, DATA)
        holds, writes, reads = [], [], []

        def mmio(cpu, event, address, size, value, _):
            self.assertEqual(size, 4)
            if event == uc.UC_MEM_WRITE:
                self.assertIn(address, (SIO+0x18, SIO+0x20))
                self.assertEqual(value, (1 << 25) | (1 << 2))
                writes.append(int(address == SIO+0x18))
            else:
                self.assertEqual(address, SIO+4)
                sensed = writes[-1] if wiring == "connected" else int(wiring == "stuck_high")
                # Set unrelated input bits to check that exactly GP3 is sampled.
                cpu.mem_write(address, struct.pack("<I", 0xFFFF_FFF7 | (sensed << 3)))
                reads.append(sensed)

        def wait(cpu, address, size, _):
            self.assertEqual(cpu.reg_read(rv.UC_RISCV_REG_SP) % 16, 0)
            holds.append(cpu.reg_read(rv.UC_RISCV_REG_A0))
            for reg in (rv.UC_RISCV_REG_T0, rv.UC_RISCV_REG_T1, rv.UC_RISCV_REG_T2,
                        rv.UC_RISCV_REG_A0, rv.UC_RISCV_REG_A1):
                cpu.reg_write(reg, 0xBAD0)

        cpu.hook_add(uc.UC_HOOK_MEM_READ | uc.UC_HOOK_MEM_WRITE, mmio, begin=SIO, end=SIO+4095)
        cpu.hook_add(uc.UC_HOOK_CODE, wait, begin=WAIT, end=WAIT)
        cpu.emu_start(entry, DONE, count=512)
        self.assertEqual(cpu.reg_read(rv.UC_RISCV_REG_PC), DONE)
        self.assertEqual(cpu.reg_read(rv.UC_RISCV_REG_A0), 7)
        for reg, val in saved.items():
            self.assertEqual(cpu.reg_read(reg), val)
        self.assertEqual(writes, [0, 1, 0, 1, 0, 1, 0])
        self.assertEqual(holds, [20] + [250] * 6)
        self.assertEqual(cpu.mem_read(DATA-4, 36), b"\xCC"*4 + struct.pack("<7I", *reads) + b"\xCC"*4)
        return "".join(map(str, reads))

    def test_loopback(self):
        self.assertEqual(self.execute("connected"), "0101010")

    def test_disconnected_with_pull_down(self):
        self.assertEqual(self.execute("open"), "0000000")

    def test_stuck_high(self):
        self.assertEqual(self.execute("stuck_high"), "1111111")


if __name__ == "__main__":
    unittest.main(verbosity=2)
