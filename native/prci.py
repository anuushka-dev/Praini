"""FE310-G002 clock model for the supported direct and bypass paths.

The simulation assumes a nominal 72 MHz ring and a 16 MHz crystal.
Read counts model crystal startup. Actual trim, startup time and frequency
depend on the board and oscillator calibration.
"""

PRCI = 0x10008000
HFROSCCFG, HFXOSCCFG, PLLCFG, PLLOUTDIV = 0, 4, 8, 12
ENABLE, READY = 1 << 30, 1 << 31
SELECT = 1 << 16
PLL_RESET = 0x00060DF1  # Bypass, crystal reference, ring drives the core.
DIV_BY_ONE = 1 << 8


class Clock:
    def __init__(self, hfx_ready_after=1):
        if hfx_ready_after is not None and (type(hfx_ready_after) is not int or hfx_ready_after < 0):
            raise ValueError("Expected a nonnegative oscillator read count or None")
        self._delay = hfx_ready_after
        self._reads = 0
        self.writes = []
        self.registers = {
            HFROSCCFG: READY | ENABLE | (16 << 16) | 4,
            HFXOSCCFG: ENABLE | (READY if self._delay == 0 else 0),
            PLLCFG: PLL_RESET,
            PLLOUTDIV: DIV_BY_ONE,
        }

    @property
    def source(self):
        return "hfxosc" if self.registers[PLLCFG] & SELECT else "hfrosc"

    @property
    def divisor(self):
        return 1 if self.source == "hfxosc" else (self.registers[HFROSCCFG] & 63) + 1

    @property
    def hz(self):
        return 16_000_000.0 if self.source == "hfxosc" else 72_000_000 / self.divisor

    def read(self, offset):
        if offset not in self.registers:
            raise ValueError(f"Invalid PRCI offset {offset:#x}")
        if offset == HFXOSCCFG and self.registers[offset] == ENABLE and self._delay is not None:
            self._reads += 1
            if self._reads >= self._delay:
                self.registers[offset] |= READY
        return self.registers[offset]

    def write(self, offset, value):
        if offset not in self.registers or not 0 <= value <= 0xFFFFFFFF:
            raise ValueError(f"Invalid PRCI word write at offset {offset:#x}")
        old = self.registers[offset]
        new = value
        if offset == HFROSCCFG:
            if (value ^ old) & ~(READY | 63):
                raise ValueError("Only the HFROSC divider may change")
            new = (old & ~63) | (value & 63)
        elif offset == HFXOSCCFG:
            if value & ~(ENABLE | READY):
                raise ValueError("Reserved HFXOSC bits must be zero")
            if not value & ENABLE:
                if self.source == "hfxosc":
                    raise ValueError("Cannot disable the active HFXOSC")
                self._reads = 0
                new = 0
            else:
                # A redundant enable preserves startup progress and RO status.
                new = ENABLE | (READY if self._delay == 0 else old & READY)
        elif offset == PLLCFG:
            if value & ~SELECT != PLL_RESET or self.registers[PLLOUTDIV] != DIV_BY_ONE:
                raise ValueError("Only the bypassed crystal path and reset PLL settings are supported")
            target = HFXOSCCFG if value & SELECT else HFROSCCFG
            if self.registers[target] & (ENABLE | READY) != (ENABLE | READY):
                raise ValueError("Selected oscillator is disabled or not ready")
        elif value != DIV_BY_ONE:
            raise ValueError("PLL output divider must remain at divide by one")
        self.registers[offset] = new
        self.writes.append((offset, value))
