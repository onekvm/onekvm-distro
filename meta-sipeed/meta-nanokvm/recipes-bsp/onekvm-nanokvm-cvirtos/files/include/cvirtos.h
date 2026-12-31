/* SPDX-License-Identifier: GPL-2.0-only */
#ifndef CVIRTOS_H
#define CVIRTOS_H

#include "onekvm_oled_ipc.h"
#include "onekvm_ghash_ipc.h"

#include <stddef.h>
#include <stdint.h>

/* SG2002 time CSR is 25 MHz. */
#define TIME_TICKS_PER_MS 25000ULL

struct oled_dev {
	uint8_t addr;
	uint8_t width;
	uint8_t pages;
	uint8_t col_off;
	uint8_t page_off;
	uint8_t remap;
	uint8_t com;
	int use_i2c1;
};

extern volatile struct onekvm_oled_shm *const shm;
extern struct oled_dev dev;
extern uint8_t last_frame[ONEKVM_OLED_MAX_FRAME];
extern int have_last;
extern int display_asleep;

extern const uint8_t pcie_install_frame[256];
extern const uint8_t pcie_recovery_frame[256];
extern const uint8_t cube_install_rle[];
extern const unsigned int cube_install_rle_len;
extern const uint8_t cube_recovery_rle[];
extern const unsigned int cube_recovery_rle_len;

uint64_t rdtime64(void);
void c906_dcache_invalidate_range(uintptr_t start, size_t size);
void c906_dcache_clean_range(uintptr_t start, size_t size);
void mmio_write32(unsigned long addr, uint32_t value);
uint32_t mmio_read32(unsigned long addr);
void uart_putc(char ch);
void uart_puts(const char *s);
void uart_hex(uint32_t value);
void delay_us(unsigned int us);
void delay_ms(unsigned int ms);
void memcpy_u8(uint8_t *dst, const uint8_t *src, unsigned int n);
void memset_u8(uint8_t *dst, uint8_t v, unsigned int n);
int memcmp_u8(const uint8_t *a, const uint8_t *b, unsigned int n);

void ghash_init(void);
int ghash_poll(void);
void ghash_notify_linux(void);

int gpio_i2c_write(uint8_t addr, uint8_t control, const uint8_t *data,
		   unsigned int len);
int i2c1_write(uint8_t addr, uint8_t control, const uint8_t *data,
	       unsigned int len);
int i2c1_enable(int on);
void setup_gpio_i2c_pins(void);
void gpio_oled_reset(void);
void setup_i2c1_pins(void);
void restore_i2c1_pins(void);

int oled_cmd(uint8_t cmd);
void oled_wake(void);
int oled_init_panel(void);
int oled_write_page(int page, int first, int count, const uint8_t *bytes);
int oled_blit(const uint8_t *frame);
int oled_flush(void);
int oled_show(const uint8_t *frame);
int oled_show_diff(const uint8_t *prev, const uint8_t *next);
int oled_rearm(void);
int oled_off(void);
int probe_oled(void);

#ifdef PCIE_DIAGNOSTICS
int gpio_i2c_idle(void);
int show_text(const char *top, const char *bottom);
void diagnostic_start(void);
void diagnostic_poll(void);
#endif

void blink_arm(uint32_t cmd);
void blink_clear(void);
void blink_poll(void);
void boot_anim_stop(void);
void boot_anim_poll(void);
int show_boot(void);
int show_install(void);
int show_recovery(void);

#endif
