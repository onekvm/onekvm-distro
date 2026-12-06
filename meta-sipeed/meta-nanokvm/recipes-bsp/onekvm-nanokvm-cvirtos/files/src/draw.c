/* SPDX-License-Identifier: GPL-2.0-only */
#include "cvirtos.h"
#include "boot_cube.oan.h"
#include "boot_pcie.oan.h"

/*
 * Same 5x5 Latin set as onekvm-extension-nanokvm-oled canvas.hpp.
 * Each entry is 5 rows; bit (width-1) is the left column. Space is 3px.
 */
static const uint8_t font5x5[26][5] = {
	{ 14, 17, 31, 17, 17 }, { 30, 17, 30, 17, 30 },
	{ 15, 16, 16, 16, 15 }, { 30, 17, 17, 17, 30 },
	{ 31, 16, 30, 16, 31 }, { 31, 16, 30, 16, 16 },
	{ 15, 16, 23, 17, 15 }, { 17, 17, 31, 17, 17 },
	{ 31, 4, 4, 4, 31 },    { 1, 1, 1, 17, 14 },
	{ 17, 18, 28, 18, 17 }, { 16, 16, 16, 16, 31 },
	{ 17, 27, 21, 17, 17 }, { 17, 25, 21, 19, 17 },
	{ 14, 17, 17, 17, 14 }, { 30, 17, 30, 16, 16 },
	{ 14, 17, 21, 19, 15 }, { 30, 17, 30, 18, 17 },
	{ 15, 16, 14, 1, 30 },  { 31, 4, 4, 4, 4 },
	{ 17, 17, 17, 17, 14 }, { 17, 17, 17, 10, 4 },
	{ 17, 17, 21, 27, 17 }, { 17, 10, 4, 10, 17 },
	{ 17, 10, 4, 4, 4 },    { 31, 2, 4, 8, 31 },
};

#define OAN_OP_FRAME    1
#define OAN_OP_SLEEP    2
#define OAN_OP_INVERT_X 3
#define OAN_OP_INVERT_Y 4
#define OAN_OP_LOOP     5
#define OAN_MAX_EVENTS  160

static uint32_t blink_cmd;
static uint64_t blink_next;
static int blink_blank;
static int boot_oan_on;
static const uint8_t *boot_oan;
static unsigned int boot_oan_len;
static uint16_t boot_oan_width;
static uint16_t boot_oan_height;
static uint32_t boot_oan_events;
static unsigned int boot_oan_frame_bytes;
static uint16_t boot_oan_off[OAN_MAX_EVENTS];
static uint32_t boot_oan_pc;
static uint64_t boot_oan_due;

static char ascii_upper(char ch)
{
	if (ch >= 'a' && ch <= 'z')
		return (char)(ch - 'a' + 'A');
	return ch;
}

static int glyph_width(char ch)
{
	ch = ascii_upper(ch);
	if (ch >= 'A' && ch <= 'Z')
		return 5;
	return 3;
}

static void glyph_or(uint8_t *frame, int width, int pages, int x, int y,
		     char ch, int scale)
{
	const uint8_t *rows;
	int gw;
	int gx, gy, sx, sy;

	ch = ascii_upper(ch);
	if (ch < 'A' || ch > 'Z')
		return;
	rows = font5x5[ch - 'A'];
	gw = 5;
	for (gy = 0; gy < 5; gy++) {
		uint8_t bits = rows[gy];

		for (gx = 0; gx < gw; gx++) {
			if ((bits & (1U << (gw - 1 - gx))) == 0)
				continue;
			for (sy = 0; sy < scale; sy++) {
				int py = y + gy * scale + sy;
				int page;

				if (py < 0 || (py >> 3) >= pages)
					continue;
				page = py >> 3;
				for (sx = 0; sx < scale; sx++) {
					int px = x + gx * scale + sx;

					if (px < 0 || px >= width)
						continue;
					frame[page * width + px] |=
						(uint8_t)(1U << (py & 7));
				}
			}
		}
	}
}

static int text_width(const char *text, int scale)
{
	int width = 0;

	if (scale < 1)
		scale = 1;
	while (*text) {
		width += (glyph_width(*text) + 1) * scale;
		text++;
	}
	if (width == 0)
		return 0;
	return width - scale;
}

static void draw_centered(uint8_t *frame, const char *text, int y, int scale)
{
	int width = text_width(text, scale);
	int x = ((int)dev.width - width) / 2;

	if (x < 0)
		x = 0;
	while (*text) {
		char ch = ascii_upper(*text);
		int advance = (glyph_width(ch) + 1) * scale;

		glyph_or(frame, dev.width, dev.pages, x, y, ch, scale);
		x += advance;
		text++;
	}
}

static void render_status(uint8_t *frame, const char *top, const char *bottom)
{
	int scale = dev.width >= 128 ? 2 : 1;
	int top_y = dev.width >= 128 ? 17 : 9;
	int bot_y = dev.width >= 128 ? 37 : 17;

	memset_u8(frame, 0, (unsigned int)dev.width * dev.pages);
	draw_centered(frame, top, top_y, scale);
	draw_centered(frame, bottom, bot_y, scale);
}

static int show_text(const char *top, const char *bottom)
{
	render_status(last_frame, top, bottom);
	have_last = 1;
	return oled_flush();
}

void boot_anim_stop(void)
{
	boot_oan_on = 0;
}

static void invert_column(unsigned int col)
{
	int page;

	if (col >= dev.width || !have_last)
		return;
	for (page = 0; page < dev.pages; page++)
		last_frame[(unsigned int)page * dev.width + col] ^= 0xff;
}

static void invert_row(unsigned int y)
{
	unsigned int x;
	uint8_t bit;
	unsigned int page;

	if (y >= (unsigned int)dev.pages * 8U || !have_last)
		return;
	bit = (uint8_t)(1U << (y & 7U));
	page = y >> 3;
	for (x = 0; x < dev.width; x++)
		last_frame[page * dev.width + x] ^= bit;
}

static int commit_diff(const uint8_t *prev)
{
	unsigned int bytes = (unsigned int)dev.width * dev.pages;

	if (!have_last || bytes == 0)
		return -1;
	return oled_show_diff(prev, last_frame);
}

static unsigned int oan_event_size(const uint8_t *p)
{
	switch (p[0]) {
	case OAN_OP_FRAME:
		return 3U + boot_oan_frame_bytes;
	case OAN_OP_SLEEP:
		return 3;
	case OAN_OP_INVERT_X:
	case OAN_OP_INVERT_Y:
		return 5;
	case OAN_OP_LOOP:
		return 3;
	default:
		return 0;
	}
}

static uint16_t oan_u16(const uint8_t *p)
{
	return (uint16_t)(p[0] | ((uint16_t)p[1] << 8));
}

static uint32_t oan_u32(const uint8_t *p)
{
	return (uint32_t)p[0] | ((uint32_t)p[1] << 8) |
	       ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}

static int oan_index_events(void)
{
	unsigned int off = 14;
	uint32_t i;

	if (boot_oan_events == 0 || boot_oan_events > OAN_MAX_EVENTS)
		return -1;
	for (i = 0; i < boot_oan_events; i++) {
		unsigned int size;

		if (off >= boot_oan_len)
			return -1;
		boot_oan_off[i] = (uint16_t)off;
		size = oan_event_size(boot_oan + off);
		if (size == 0 || off + size > boot_oan_len)
			return -1;
		off += size;
	}
	return off == boot_oan_len ? 0 : -1;
}

static void oan_schedule(uint64_t now, uint16_t delay_ms)
{
	/* Schedule from *now* (after I2C), never catch up a backlog of
	 * invert events. A stall must skip time, not skip columns. */
	boot_oan_due = now + (uint64_t)delay_ms * TIME_TICKS_PER_MS;
}

static int oan_run_one(void)
{
	unsigned int hops = 0;

	while (boot_oan_on && hops++ < boot_oan_events) {
		const uint8_t *p;
		uint8_t op;
		uint16_t delay;

		if (boot_oan_pc >= boot_oan_events) {
			boot_oan_on = 0;
			return 0;
		}
		p = boot_oan + boot_oan_off[boot_oan_pc];
		op = p[0];
		if (op == OAN_OP_LOOP) {
			uint16_t target = oan_u16(p + 1);

			if (target >= boot_oan_events || target == boot_oan_pc) {
				boot_oan_on = 0;
				return -1;
			}
			boot_oan_pc = target;
			continue;
		}
		if (op == OAN_OP_FRAME) {
			delay = oan_u16(p + 1);
			if (boot_oan_frame_bytes >
			    (unsigned int)dev.width * dev.pages) {
				boot_oan_on = 0;
				return -1;
			}
			if (have_last) {
				uint8_t prev[ONEKVM_OLED_MAX_FRAME];

				memcpy_u8(prev, last_frame, boot_oan_frame_bytes);
				memcpy_u8(last_frame, p + 3, boot_oan_frame_bytes);
				if (commit_diff(prev))
					return -1;
			} else {
				memcpy_u8(last_frame, p + 3, boot_oan_frame_bytes);
				have_last = 1;
				if (oled_flush())
					return -1;
			}
		} else if (op == OAN_OP_SLEEP) {
			delay = oan_u16(p + 1);
		} else if (op == OAN_OP_INVERT_X) {
			uint8_t prev[ONEKVM_OLED_MAX_FRAME];
			unsigned int bytes =
				(unsigned int)dev.width * dev.pages;
			uint16_t x = oan_u16(p + 1);

			delay = oan_u16(p + 3);
			if (!have_last)
				return -1;
			memcpy_u8(prev, last_frame, bytes);
			invert_column(x);
			if (commit_diff(prev))
				return -1;
		} else if (op == OAN_OP_INVERT_Y) {
			uint8_t prev[ONEKVM_OLED_MAX_FRAME];
			unsigned int bytes =
				(unsigned int)dev.width * dev.pages;
			uint16_t y = oan_u16(p + 1);

			delay = oan_u16(p + 3);
			if (!have_last)
				return -1;
			memcpy_u8(prev, last_frame, bytes);
			invert_row(y);
			if (commit_diff(prev))
				return -1;
		} else {
			boot_oan_on = 0;
			return -1;
		}
		boot_oan_pc++;
		oan_schedule(rdtime64(), delay);
		return 0;
	}
	boot_oan_on = 0;
	return -1;
}

static int oan_start(const uint8_t *data, unsigned int len)
{
	if (len < 14 || memcmp_u8(data, (const uint8_t *)"OAN2", 4) != 0)
		return -1;
	boot_oan = data;
	boot_oan_len = len;
	boot_oan_width = oan_u16(data + 4);
	boot_oan_height = oan_u16(data + 6);
	boot_oan_events = oan_u32(data + 10);
	boot_oan_frame_bytes =
		(unsigned int)boot_oan_width * (boot_oan_height / 8U);
	if (boot_oan_width != dev.width ||
	    boot_oan_height != (uint16_t)dev.pages * 8U ||
	    boot_oan_frame_bytes == 0)
		return -1;
	if (oan_index_events())
		return -1;
	boot_oan_pc = 0;
	boot_oan_on = 1;
	return oan_run_one();
}

void boot_anim_poll(void)
{
	if (!boot_oan_on)
		return;
	if (rdtime64() < boot_oan_due)
		return;
	(void)oan_run_one();
}

int show_boot(void)
{
	int oan_ok;

	if (dev.width >= 128)
		oan_ok = oan_start(boot_cube_oan, boot_cube_oan_len);
	else
		oan_ok = oan_start(boot_pcie_oan, boot_pcie_oan_len);
	if (oan_ok == 0) {
		uart_puts("oled: oan boot\n");
		return 0;
	}
	uart_puts("oled: oan fallback\n");
	if (shm->variant == ONEKVM_OLED_VARIANT_PCIE)
		return show_text("BOOTING", "PLEASE WAIT");
	return show_text("PLEASE WAIT", "BOOTING");
}

void blink_arm(uint32_t cmd)
{
	blink_cmd = cmd;
	blink_blank = 0;
	/* Official first period is 3s on, then 1s off / 2s on. */
	blink_next = rdtime64() + TIME_TICKS_PER_MS * 3000ULL;
}

void blink_clear(void)
{
	if (blink_blank) {
		oled_cmd(0xaf);
		display_asleep = 0;
	}
	blink_cmd = 0;
	blink_blank = 0;
}

void blink_poll(void)
{
	uint64_t now;

	if (!blink_cmd)
		return;
	now = rdtime64();
	if (now < blink_next)
		return;
	if (blink_blank) {
		oled_cmd(0xaf);
		display_asleep = 0;
		blink_blank = 0;
		blink_next = now + TIME_TICKS_PER_MS * 2000ULL;
	} else {
		oled_cmd(0xae);
		display_asleep = 1;
		blink_blank = 1;
		blink_next = now + TIME_TICKS_PER_MS * 1000ULL;
	}
}

static int show_stock(const uint8_t *frame, unsigned int bytes)
{
	if (bytes > (unsigned int)dev.width * dev.pages)
		return -1;
	memcpy_u8(last_frame, frame, bytes);
	have_last = 1;
	return oled_flush();
}

static int decode_rle(uint8_t *dst, unsigned int dst_len,
		      const uint8_t *src, unsigned int src_len)
{
	unsigned int di = 0;
	unsigned int si = 0;

	while (si + 1 < src_len && di < dst_len) {
		unsigned int run = src[si++];
		uint8_t value = src[si++];

		if (di + run > dst_len)
			return -1;
		memset_u8(dst + di, value, run);
		di += run;
	}
	return di == dst_len ? 0 : -1;
}

static int show_rle(const uint8_t *rle, unsigned int rle_len)
{
	uint8_t frame[ONEKVM_OLED_MAX_FRAME];
	unsigned int bytes = (unsigned int)dev.width * dev.pages;

	if (bytes == 0 || bytes > ONEKVM_OLED_MAX_FRAME)
		return -1;
	if (decode_rle(frame, bytes, rle, rle_len))
		return -1;
	return show_stock(frame, bytes);
}

static int show_lines(const char *a, int ya, const char *b, int yb,
		      const char *c, int yc, int scale)
{
	memset_u8(last_frame, 0, (unsigned int)dev.width * dev.pages);
	if (a)
		draw_centered(last_frame, a, ya, scale);
	if (b)
		draw_centered(last_frame, b, yb, scale);
	if (c)
		draw_centered(last_frame, c, yc, scale);
	have_last = 1;
	return oled_flush();
}

int show_install(void)
{
	if (shm->variant == ONEKVM_OLED_VARIANT_PCIE)
		return show_stock(pcie_install_frame, sizeof(pcie_install_frame));
	if (show_rle(cube_install_rle, cube_install_rle_len) == 0)
		return 0;
	return show_lines("please wait", 9, "Installing", 27, "os", 44, 2);
}

int show_recovery(void)
{
	if (shm->variant == ONEKVM_OLED_VARIANT_PCIE)
		return show_stock(pcie_recovery_frame,
				  sizeof(pcie_recovery_frame));
	if (show_rle(cube_recovery_rle, cube_recovery_rle_len) == 0)
		return 0;
	return show_lines("Recovery", 17, "MODE", 37, 0, 0, 2);
}
