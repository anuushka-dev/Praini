/* Pico SDK adapter. All output transitions and input samples come from Praini. */
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "pico/stdlib.h"
#include "pico/unique_id.h"
#include "hardware/regs/sio.h"

#if !PICO_RP2350 || !defined(__riscv) || !PICO_NO_FLASH || PICO_DEFAULT_LED_PIN != 25
#error "This test requires a non-wireless RP2350 Pico 2 and a RAM-only RISC-V build"
#endif
_Static_assert(SIO_BASE == 0xd0000000u && SIO_GPIO_IN_OFFSET == 4 &&
               SIO_GPIO_OUT_SET_OFFSET == 0x18 && SIO_GPIO_OUT_CLR_OFFSET == 0x20,
               "Praini SIO offsets differ from the selected SDK");
enum { DRIVE = 2, SENSE = 3, LED = 25, SAMPLES = 7, NONCE = 16 };
extern uint32_t praini_pulse(void (*delay_ms)(uint32_t), uint32_t *samples);

static void run_test(const char *nonce) {
    uint32_t samples[SAMPLES];
    memset(samples, 0xff, sizeof samples);
    const uint64_t start = time_us_64();
    const uint32_t count = praini_pulse(sleep_ms, samples);
    const uint32_t elapsed = (uint32_t)(time_us_64() - start);
    if (!nonce || count != SAMPLES) return;

    char id[2 * PICO_UNIQUE_BOARD_ID_SIZE_BYTES + 1];
    pico_get_unique_board_id_string(id, sizeof id);
    char bits[SAMPLES + 1] = {0};
    for (unsigned i = 0; i < SAMPLES; ++i) {
        if (samples[i] > 1) return;
        bits[i] = '0' + samples[i];
    }
    printf("PRAINI %s %s %s %lu %s\n", nonce, PULSE_DIGEST, id, (unsigned long)elapsed, bits);
    stdio_flush();
}

int main(void) {
    stdio_init_all();
    gpio_init(SENSE);
    gpio_set_dir(SENSE, GPIO_IN);
    gpio_pull_down(SENSE);
    gpio_init(DRIVE);
    gpio_init(LED);
    gpio_set_dir(DRIVE, GPIO_OUT);
    gpio_set_dir(LED, GPIO_OUT);
    run_test(NULL);  // Visible at boot. Only fresh USB requests produce a record.

    char request[7 + NONCE + 1];
    size_t used = 0;
    for (;;) {
        int ch = getchar_timeout_us(10000);
        if (ch < 0) continue;
        if (ch == '\n') {
            if (used == sizeof request - 1 && !memcmp(request, "PRAINI ", 7)) {
                request[used] = '\0';
                if (strspn(request + 7, "0123456789abcdef") == NONCE) {
                    run_test(request + 7);
                }
            }
            used = 0;
        } else if (used < sizeof request) {
            request[used++] = (char)ch;
        }
    }
}
