/* SPDX-License-Identifier: GPL-2.0-only */
#ifndef ONEKVM_OLED_IPC_H
#define ONEKVM_OLED_IPC_H

#include <stdint.h>

#define ONEKVM_OLED_SHM_PHYS  0x8FFF0000UL
#define ONEKVM_OLED_SHM_SIZE  0x1000UL
#define ONEKVM_OLED_SHM_MAGIC 0x44454C4FU /* 'OLED' */

#define ONEKVM_OLED_MAX_FRAME 1024U

enum onekvm_oled_cmd {
	ONEKVM_OLED_CMD_NONE = 0,
	ONEKVM_OLED_CMD_FRAME,
	ONEKVM_OLED_CMD_BOOT,
	ONEKVM_OLED_CMD_INSTALL,
	ONEKVM_OLED_CMD_RECOVERY,
	ONEKVM_OLED_CMD_OFF,
};

enum onekvm_oled_variant {
	ONEKVM_OLED_VARIANT_NONE = 0,
	ONEKVM_OLED_VARIANT_PCIE,
	ONEKVM_OLED_VARIANT_CUBE_GPIO,
	ONEKVM_OLED_VARIANT_CUBE_I2C1,
};

#define ONEKVM_OLED_FLAG_GPIO_OWNED  (1U << 0)
#define ONEKVM_OLED_FLAG_READY       (1U << 1)

#define ONEKVM_OLED_LOCK_FREE   0U
#define ONEKVM_OLED_LOCK_LINUX  1U
#define ONEKVM_OLED_LOCK_RTOS   2U

struct onekvm_oled_shm {
	uint32_t magic;
	uint32_t seq;
	uint32_t ack;
	uint32_t cmd;
	uint32_t variant;
	uint32_t width;
	uint32_t height;
	uint32_t flags;
	uint8_t frame[ONEKVM_OLED_MAX_FRAME];
	uint32_t lock;
} __attribute__((packed));

#define ONEKVM_OLED_GPIOA_SCL_BIT  15U
#define ONEKVM_OLED_GPIOA_EN_BIT   22U
#define ONEKVM_OLED_GPIOA_SDA_BIT  27U
#define ONEKVM_OLED_GPIOA_MASK     ((1U << 15) | (1U << 22) | (1U << 27))

#endif
