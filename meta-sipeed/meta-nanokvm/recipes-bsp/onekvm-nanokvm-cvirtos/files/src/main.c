/* SPDX-License-Identifier: GPL-2.0-only */
#include "cvirtos.h"

#define MAILBOX_BASE    0x01900000UL
#define MAILBOX_MAX_NUM 8
#define RECEIVE_CPU     2
#define SEND_TO_CPU1    1

#define IP_SYSTEM 6
#define SYS_CMD_INFO_LINUX_INIT_DONE 0x51
#define SYS_CMD_INFO_RTOS_INIT_DONE  0x52
#define SYS_CMD_INFO_LINUX           0x55

static uint32_t last_seq;
static uint32_t dummy_transfer[16];
static uint8_t pending_frame[ONEKVM_OLED_MAX_FRAME];

static int shm_lock(uint32_t owner)
{
	unsigned int spins = 100000;

	while (spins--) {
		c906_dcache_invalidate_range((uintptr_t)&shm->lock,
					      sizeof(shm->lock));
		if (shm->lock == 0) {
			shm->lock = owner;
			c906_dcache_clean_range((uintptr_t)&shm->lock,
						 sizeof(shm->lock));
			return 0;
		}
	}
	return -1;
}

static void shm_unlock(void)
{
	shm->lock = 0;
	c906_dcache_clean_range((uintptr_t)&shm->lock, sizeof(shm->lock));
}

static int __attribute__((noinline)) apply_cmd(uint32_t cmd, const uint8_t *frame)
{
	unsigned int bytes;

	if (shm->variant == ONEKVM_OLED_VARIANT_NONE)
		return 0;
	bytes = (unsigned int)dev.width * dev.pages;
	switch (cmd) {
	case ONEKVM_OLED_CMD_BOOT:
		blink_clear();
		oled_wake();
		return show_boot();
	case ONEKVM_OLED_CMD_INSTALL:
		boot_anim_stop();
		oled_wake();
		uart_puts("oled: install\n");
		if (show_install())
			return -1;
		blink_arm(cmd);
		return 0;
	case ONEKVM_OLED_CMD_RECOVERY:
		boot_anim_stop();
		oled_wake();
		uart_puts("oled: recovery\n");
		if (show_recovery())
			return -1;
		blink_arm(cmd);
		return 0;
	case ONEKVM_OLED_CMD_OFF:
		boot_anim_stop();
		blink_clear();
		return oled_off();
	case ONEKVM_OLED_CMD_FRAME:
		boot_anim_stop();
		blink_clear();
		oled_wake();
		if (bytes > ONEKVM_OLED_MAX_FRAME)
			return -1;
		if (have_last && !memcmp_u8(last_frame, frame, bytes))
			return 0;
		if (!have_last) {
			memcpy_u8(last_frame, frame, bytes);
			have_last = 1;
			return oled_flush();
		}
		if (oled_show_diff(last_frame, frame))
			return -1;
		memcpy_u8(last_frame, frame, bytes);
		return 0;
	default:
		return 0;
	}
}

struct cmdqu {
	uint8_t ip_id;
	uint8_t cmd_id : 7;
	uint8_t block : 1;
	uint8_t linux_valid;
	uint8_t rtos_valid;
	uint32_t param_ptr;
} __attribute__((packed));

void ghash_notify_linux(void)
{
	/* Mailbox SRAM is uninitialized at boot. Searching for an "empty"
	 * slot sees garbage and never rings. Use a dedicated slot. */
	const unsigned int slot = 7;
	volatile uint32_t *context = (volatile uint32_t *)(MAILBOX_BASE + 0x400);

	context[slot * 2] = (1U << 24);
	context[slot * 2 + 1] = 0;
	mmio_write32(MAILBOX_BASE + 0x10 + SEND_TO_CPU1 * 0x10, 1U << slot);
	mmio_write32(MAILBOX_BASE + SEND_TO_CPU1 * 4,
		     mmio_read32(MAILBOX_BASE + SEND_TO_CPU1 * 4) | (1U << slot));
	mmio_write32(MAILBOX_BASE + 0x60, 1U << slot);
}

static void mailbox_reply(struct cmdqu *cmd)
{
	volatile uint32_t *context = (volatile uint32_t *)(MAILBOX_BASE + 0x400);
	int slot;

	for (slot = 0; slot < MAILBOX_MAX_NUM; slot++) {
		uint32_t word = context[slot * 2];
		if (((word >> 16) & 0xff) == 0 && ((word >> 24) & 0xff) == 0) {
			uint32_t packed;

			cmd->rtos_valid = 1;
			cmd->linux_valid = 0;
			packed = (uint32_t)cmd->ip_id |
				 ((uint32_t)cmd->cmd_id << 8) |
				 ((uint32_t)cmd->block << 15) |
				 (1U << 24);
			context[slot * 2] = packed;
			context[slot * 2 + 1] = cmd->param_ptr;
			mmio_write32(MAILBOX_BASE + 0x10 + SEND_TO_CPU1 * 0x10,
				     1U << slot);
			mmio_write32(MAILBOX_BASE + SEND_TO_CPU1 * 4,
				     mmio_read32(MAILBOX_BASE + SEND_TO_CPU1 * 4) |
					     (1U << slot));
			mmio_write32(MAILBOX_BASE + 0x60, 1U << slot);
			return;
		}
	}
}

static void mailbox_poll(void)
{
	volatile uint32_t *set_int =
		(volatile uint32_t *)(MAILBOX_BASE + 0x10 + RECEIVE_CPU * 0x10 + 8);
	volatile uint32_t *clr =
		(volatile uint32_t *)(MAILBOX_BASE + 0x10 + RECEIVE_CPU * 0x10);
	volatile uint32_t *en =
		(volatile uint32_t *)(MAILBOX_BASE + RECEIVE_CPU * 4);
	volatile uint32_t *context = (volatile uint32_t *)(MAILBOX_BASE + 0x400);
	uint32_t pending = *set_int & 0xff;
	int i;

	if (!pending)
		return;
	for (i = 0; i < MAILBOX_MAX_NUM; i++) {
		struct cmdqu cmd;
		uint32_t word;

		if ((pending & (1U << i)) == 0)
			continue;
		*clr = 1U << i;
		*en = *en & ~(1U << i);
		word = context[i * 2];
		cmd.ip_id = (uint8_t)(word & 0xff);
		cmd.cmd_id = (uint8_t)((word >> 8) & 0x7f);
		cmd.block = (uint8_t)((word >> 15) & 1);
		cmd.linux_valid = (uint8_t)((word >> 16) & 0xff);
		cmd.rtos_valid = (uint8_t)((word >> 24) & 0xff);
		cmd.param_ptr = context[i * 2 + 1];
		context[i * 2] = 0;
		context[i * 2 + 1] = 0;
		if (!cmd.linux_valid)
			continue;
		if (cmd.ip_id == IP_SYSTEM &&
		    cmd.cmd_id == SYS_CMD_INFO_LINUX_INIT_DONE) {
			cmd.cmd_id = SYS_CMD_INFO_RTOS_INIT_DONE;
			cmd.param_ptr = (uint32_t)(uintptr_t)dummy_transfer;
			mailbox_reply(&cmd);
		} else if (cmd.ip_id == IP_SYSTEM &&
			   cmd.cmd_id == SYS_CMD_INFO_LINUX) {
			/* Frame notification; the payload is already in shm. */
		}
	}
}

static void consume_shm(void)
{
	uint32_t seq;
	uint32_t cmd;
	unsigned int bytes;

	c906_dcache_invalidate_range((uintptr_t)&shm->seq, sizeof(shm->seq));
	seq = shm->seq;
	if (seq == last_seq)
		return;
	/* Copy under the core lock, then ACK, then I2C. Linux can post the
	 * next frame while this one is still clocking out. */
	if (shm_lock(ONEKVM_OLED_LOCK_RTOS))
		return;
	c906_dcache_invalidate_range((uintptr_t)shm, sizeof(*shm));
	seq = shm->seq;
	if (seq == last_seq) {
		shm_unlock();
		return;
	}
	cmd = shm->cmd;
	bytes = (unsigned int)dev.width * dev.pages;
	if (bytes > ONEKVM_OLED_MAX_FRAME)
		bytes = ONEKVM_OLED_MAX_FRAME;
	if (cmd == ONEKVM_OLED_CMD_FRAME && bytes)
		memcpy_u8(pending_frame, (const uint8_t *)shm->frame, bytes);
	last_seq = seq;
	shm->ack = seq;
	c906_dcache_clean_range((uintptr_t)&shm->ack, sizeof(shm->ack));
	shm_unlock();
	apply_cmd(cmd, pending_frame);
}

int main(void)
{
	unsigned long hart;

	__asm__ volatile("csrr %0, mhartid" : "=r"(hart));
	uart_puts("OLED-RTOS hart=");
	uart_hex((uint32_t)hart);
	uart_puts("\n");

	memset_u8((uint8_t *)dummy_transfer, 0, sizeof(dummy_transfer));
	ghash_init();
	memset_u8((uint8_t *)shm, 0, sizeof(*shm));
	shm->magic = ONEKVM_OLED_SHM_MAGIC;
	shm->width = 0;
	shm->height = 0;

#ifdef PCIE_DIAGNOSTICS
	diagnostic_start();
#else
	if (probe_oled() == 0) {
		shm->width = dev.width;
		shm->height = (uint32_t)dev.pages * 8U;
		if (oled_init_panel() == 0) {
			uart_puts("oled: init ok, drawing boot\n");
			show_boot();
		} else {
			uart_puts("oled: init fail\n");
		}
	}
#endif
	c906_dcache_clean_range((uintptr_t)shm, sizeof(*shm));

	for (;;) {
		ghash_poll();
		mailbox_poll();
#ifdef PCIE_DIAGNOSTICS
		if (!last_seq)
			diagnostic_poll();
#endif
		consume_shm();
		blink_poll();
		boot_anim_poll();
	}
}
