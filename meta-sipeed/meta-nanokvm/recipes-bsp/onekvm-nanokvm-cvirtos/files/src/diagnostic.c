/* SPDX-License-Identifier: GPL-2.0-only */
#include "cvirtos.h"

/* Keep the two writers on separate cache lines, beyond the last IPC
 * member (lock at +0x420). U-Boot and Linux never touch the I2C bus. */
#define BOOT_STAGE (ONEKVM_OLED_SHM_PHYS + 0x800)
#define BOOT_RESULT (ONEKVM_OLED_SHM_PHYS + 0x880)
#define BOOT_TAG 0x4f4b0000U

/* The FSBL loads a flat binary. Keep text inline: there is no ELF loader
 * to apply relocations to a pointer table before the first frame. */
static const struct {
	char top[11];
	char bottom[11];
} screens[] = {
	{ "ONEKVM", "DDR OK" },
	{ "UBOOT", "SD INIT" },
	{ "SD CARD", "READ ENV" },
	{ "SD CARD", "LOAD FIT" },
	{ "LINUX", "START" },
	{ "SD ERROR", "INIT FAIL" },
	{ "SD ERROR", "ENV READ" },
	{ "SD ERROR", "ENV FORMAT" },
	{ "BOOT STOP", "CHECK FIT" },
};

static unsigned int displayed;
static uint64_t next_poll;
static unsigned int failures;

static void result(uint32_t value)
{
	mmio_write32(BOOT_RESULT, value);
	c906_dcache_clean_range(BOOT_RESULT, sizeof(value));
}

/* Only publish success after the I2C controller has acknowledged every
 * page. The normal IPC ack indicates command consumption, not display. */
static int draw_stage(unsigned int stage)
{
	if (show_text(screens[stage].top, screens[stage].bottom) ||
	    !gpio_i2c_idle())
		return -1;
	displayed = stage;
	result(BOOT_TAG | stage);
	uart_puts("oled: wrote ");
	uart_puts(screens[stage].bottom);
	uart_puts("\n");
	return 0;
}

void diagnostic_start(void)
{
	unsigned int attempt;

	/* Clear residual messages from the previous warm boot before probing. */
	mmio_write32(BOOT_STAGE, 0);
	c906_dcache_clean_range(BOOT_STAGE, sizeof(uint32_t));
	result(0);
	for (attempt = 0; attempt < 4; attempt++) {
		if (attempt)
			delay_ms(40U * attempt);
		have_last = 0;
		if (probe_oled() || oled_init_panel())
			continue;

		/* SSD1306 entire-display-on bypasses display RAM. A bright
		 * rectangle followed by blank text distinguishes addressing
		 * problems from a panel that never left reset. */
		if (oled_cmd(0xa5))
			continue;
		delay_ms(250);
		if (oled_cmd(0xa4) || draw_stage(0))
			continue;

		shm->variant = ONEKVM_OLED_VARIANT_PCIE;
		shm->flags = ONEKVM_OLED_FLAG_READY | ONEKVM_OLED_FLAG_GPIO_OWNED;
		shm->width = dev.width;
		shm->height = (uint32_t)dev.pages * 8U;
		uart_puts("oled: pcie gpio ready\n");
		return;
	}
	/* Do not leave the display test pattern latched on failure. */
	if (dev.addr)
		(void)oled_cmd(0xa4);
	result(0xdead0000U);
	uart_puts("oled: pcie probe or draw failed\n");
}

void diagnostic_poll(void)
{
	uint64_t now;
	uint32_t stage;

	if (!shm->variant)
		return;
	now = rdtime64();
	if (now < next_poll)
		return;
	next_poll = now + TIME_TICKS_PER_MS * 25U;
	c906_dcache_invalidate_range(BOOT_STAGE, sizeof(stage));
	stage = mmio_read32(BOOT_STAGE) ^ BOOT_TAG;
	if (stage >= sizeof(screens) / sizeof(screens[0]) || stage == displayed)
		return;
	if (!draw_stage(stage)) {
		failures = 0;
		return;
	}
	result(0xdead0000U | stage);
	have_last = 0;
	/* Recover transient bus errors without blocking the Linux handoff. */
	if (++failures <= 2) {
		setup_gpio_i2c_pins();
		if (gpio_i2c_idle())
			(void)oled_init_panel();
	}
	next_poll = rdtime64() + TIME_TICKS_PER_MS * 250U;
}
