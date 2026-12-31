/* SPDX-License-Identifier: GPL-2.0-only */
#include "cvirtos.h"

#define OLED_PCIE_ADDR  0x3c
#define OLED_CUBE_ADDR  0x3d

volatile struct onekvm_oled_shm *const shm =
	(volatile struct onekvm_oled_shm *)ONEKVM_OLED_SHM_PHYS;

struct oled_dev dev;
uint8_t last_frame[ONEKVM_OLED_MAX_FRAME];
int have_last;
int display_asleep;

static int oled_write(uint8_t control, const uint8_t *data, unsigned int len)
{
	if (dev.use_i2c1)
		return i2c1_write(dev.addr, control, data, len);
	return gpio_i2c_write(dev.addr, control, data, len);
}

int oled_cmd(uint8_t cmd)
{
	return oled_write(0x00, &cmd, 1);
}

void oled_wake(void)
{
	/* oled_off() sends 0x8d 0x10 (charge pump off) then 0xAE.
	 * 0xAF alone leaves the panel dark. Restore the pump first. */
	static const uint8_t seq[] = { 0x8d, 0x14, 0xaf };

	if (!display_asleep)
		return;
	(void)oled_write(0x00, seq, sizeof(seq));
	display_asleep = 0;
}

int oled_init_panel(void)
{
	/* Page addressing. Horizontal 0x21/0x22 wraps this 64x32 panel. */
	static const uint8_t seq[] = {
		0xae, 0x00, 0x10, 0x40, 0x81, 0xcf, 0xa1, 0xc8,
		0xa6, 0xa8, 0x3f, 0xd3, 0x00, 0xd5, 0x80, 0xd9,
		0xf1, 0xda, 0x12, 0xdb, 0x40, 0x20, 0x02, 0x8d,
		0x14, 0xa4, 0xa6, 0xaf,
	};
	uint8_t dir[2];

	if (oled_write(0x00, seq, sizeof(seq)))
		return -1;
	dir[0] = dev.remap;
	dir[1] = dev.com;
	if (oled_write(0x00, dir, 2))
		return -1;
	display_asleep = 0;
	delay_ms(10);
	return 0;
}

int oled_flush(void)
{
	if (!have_last)
		return -1;
	return oled_blit(last_frame);
}

static int oled_page_cursor(int page, int first)
{
	uint8_t pos[3];
	int column;

	if (page < 0 || page >= dev.pages || first < 0 || first >= dev.width)
		return -1;
	column = (int)dev.col_off + first;
	pos[0] = (uint8_t)(0xb0 + dev.page_off + page);
	pos[1] = (uint8_t)(0x10 | ((column >> 4) & 0x0f));
	pos[2] = (uint8_t)(column & 0x0f);
	return oled_write(0x00, pos, sizeof(pos));
}

int oled_write_page(int page, int first, int count, const uint8_t *bytes)
{
	if (count <= 0 || first + count > dev.width)
		return -1;
	if (oled_page_cursor(page, first))
		return -1;
	return oled_write(0x40, bytes, (unsigned int)count);
}

int oled_blit(const uint8_t *frame)
{
	int page;

	if (dev.width == 0 || dev.pages == 0)
		return -1;
	for (page = 0; page < dev.pages; page++) {
		/* Crypto/video work has priority over the lowest-priority OLED
		 * refresh. Bound the non-preemptible OLED section to one page. */
		ghash_poll();
		if (oled_write_page(page, 0, dev.width,
				    frame + (unsigned int)page * dev.width))
			return -1;
		ghash_poll();
	}
	return 0;
}

int oled_show(const uint8_t *frame)
{
	if (oled_rearm())
		return -1;
	return oled_blit(frame);
}

int oled_rearm(void)
{
	static const uint8_t reset[] = {
		0x40, 0xd3, 0x00, 0xa8, 0x3f, 0xda, 0x12, 0x20, 0x02,
	};

	if (oled_write(0x00, reset, sizeof(reset)))
		return -1;
	if (oled_cmd(dev.remap) || oled_cmd(dev.com))
		return -1;
	return 0;
}

int oled_show_diff(const uint8_t *prev, const uint8_t *next)
{
	int page;

	for (page = 0; page < dev.pages; page++) {
		const uint8_t *a = prev + page * dev.width;
		const uint8_t *b = next + page * dev.width;
		int first = -1;
		int last = -1;
		int x;

		for (x = 0; x < dev.width; x++) {
			if (a[x] == b[x])
				continue;
			if (first < 0)
				first = x;
			last = x;
		}
		if (first < 0)
			continue;
		ghash_poll();
		if (oled_write_page(page, first, last - first + 1, b + first))
			return -1;
		ghash_poll();
	}
	return 0;
}

int oled_off(void)
{
	uint8_t blank[ONEKVM_OLED_MAX_FRAME];
	static const uint8_t cmds[] = { 0x8d, 0x10, 0xae };
	unsigned int bytes = (unsigned int)dev.width * dev.pages;

	if (bytes == 0 || bytes > sizeof(blank))
		bytes = sizeof(blank);
	memset_u8(blank, 0, bytes);
	if (oled_show(blank))
		return -1;
	have_last = 0;
	if (oled_write(0x00, cmds, sizeof(cmds)))
		return -1;
	display_asleep = 1;
	return 0;
}

static int probe_addr(uint8_t addr, int use_i2c1)
{
	static const uint8_t contrast[] = { 0x81, 0xcf };

	dev.addr = addr;
	dev.use_i2c1 = use_i2c1;
	return oled_write(0x00, contrast, sizeof(contrast));
}

static void fill_profile(int cube)
{
	if (cube) {
		dev.width = 128;
		dev.pages = 8;
		dev.col_off = 0;
		dev.page_off = 0;
		dev.remap = 0xa1;
		dev.com = 0xc8;
	} else {
		dev.width = 64;
		dev.pages = 4;
		dev.col_off = 32;
		dev.page_off = 8;
		dev.remap = 0xa0;
		dev.com = 0xc0;
	}
}

int probe_oled(void)
{
#ifdef PCIE_DIAGNOSTICS
	/* Known PCIe board. Do not borrow SD1 pads or probe Cube addresses. */
	setup_gpio_i2c_pins();
	if (!gpio_i2c_idle() || probe_addr(OLED_PCIE_ADDR, 0))
		return -1;
	fill_profile(0);
	return 0;
#else
	uart_puts("oled: probe i2c1 0x3d\n");
	setup_i2c1_pins();
	fill_profile(1);
	if (probe_addr(OLED_CUBE_ADDR, 1) == 0) {
		dev.use_i2c1 = 1;
		shm->variant = ONEKVM_OLED_VARIANT_CUBE_I2C1;
		shm->flags = ONEKVM_OLED_FLAG_READY;
		uart_puts("oled: alpha i2c1\n");
		return 0;
	}
	(void)i2c1_enable(0);
	restore_i2c1_pins();

	uart_puts("oled: probe gpio 0x3d/0x3c\n");
	setup_gpio_i2c_pins();
	if (probe_addr(OLED_CUBE_ADDR, 0) == 0) {
		fill_profile(1);
		dev.use_i2c1 = 0;
		shm->variant = ONEKVM_OLED_VARIANT_CUBE_GPIO;
		shm->flags = ONEKVM_OLED_FLAG_READY | ONEKVM_OLED_FLAG_GPIO_OWNED;
		uart_puts("oled: cube gpio\n");
		return 0;
	}
	if (probe_addr(OLED_PCIE_ADDR, 0) == 0) {
		fill_profile(0);
		dev.use_i2c1 = 0;
		shm->variant = ONEKVM_OLED_VARIANT_PCIE;
		shm->flags = ONEKVM_OLED_FLAG_READY | ONEKVM_OLED_FLAG_GPIO_OWNED;
		uart_puts("oled: pcie gpio\n");
		return 0;
	}

	shm->variant = ONEKVM_OLED_VARIANT_NONE;
	shm->flags = 0;
	uart_puts("oled: none\n");
	return -1;
#endif
}
