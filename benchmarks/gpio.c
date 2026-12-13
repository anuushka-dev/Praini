/* RV32I C comparison for examples/gpio.prain. Simulated GPIO only. */
#define GPIO(offset) (*(volatile unsigned *)(0x10012000u + (offset)))
#define PIN (1u << 5)

static inline void fence(void) {
    __asm__ volatile ("fence iorw, iorw" ::: "memory");
}

static inline void delay(void) {
    // Keep the ten loop iterations visible to the optimizer.
    for (unsigned count = 10; count; --count)
        __asm__ volatile ("" : "+r"(count));
}

void _start(void) {
    GPIO(0x08) &= ~PIN;
    fence();
    GPIO(0x38) &= ~PIN;
    fence();
    GPIO(0x40) &= ~PIN;
    fence();
    GPIO(0x0C) &= ~PIN;
    fence();
    GPIO(0x08) |= PIN;
    fence();

    for (unsigned i = 0; i < 3; ++i) {
        GPIO(0x0C) |= PIN;
        fence();
        delay();
        GPIO(0x0C) &= ~PIN;
        fence();
        delay();
    }
    for (;;) __asm__ volatile ("");
}
