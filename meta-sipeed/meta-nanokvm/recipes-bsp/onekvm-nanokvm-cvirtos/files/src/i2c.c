/* SPDX-License-Identifier: GPL-2.0-only */
#include "cvirtos.h"

#define GPIOA_BASE     0x03020000UL
#define GPIOA_EXT      0x03020050UL
#define PINMUX_BASE    0x03001000UL
#define I2C1_BASE      0x04010000UL

#define PINMUX_SCL     0x3c
#define PINMUX_EN      0x50
#define PINMUX_SDA     0x58
#define PINMUX_I2C1_A  0xd0
#define PINMUX_I2C1_EN 0xd4
#define PINMUX_I2C1_B  0xdc

#define GPIOA_SCL      (1U << ONEKVM_OLED_GPIOA_SCL_BIT)
#define GPIOA_EN       (1U << ONEKVM_OLED_GPIOA_EN_BIT)
#define GPIOA_SDA      (1U << ONEKVM_OLED_GPIOA_SDA_BIT)

#define DW_IC_CON      0x00
#define DW_IC_TAR      0x04
#define DW_IC_DATA_CMD 0x10
#define DW_IC_RAW_INTR 0x34
#define DW_IC_CLR_TX_ABRT 0x54
#define DW_IC_ENABLE   0x6c
#define DW_IC_STATUS   0x70
#define DW_IC_ENABLE_STATUS 0x9c

static volatile uint32_t *const gpioa_dr = (volatile uint32_t *)GPIOA_BASE;
static volatile uint32_t *const gpioa_ddr = (volatile uint32_t *)(GPIOA_BASE + 4);

static uint32_t saved_i2c1_a;
static uint32_t saved_i2c1_b;
static uint32_t saved_i2c1_en;
static int i2c1_pinmux_saved;

static void gpioa_rmw(uint32_t set, uint32_t clear)
{
	uint32_t value = *gpioa_dr;

	value = (value | set) & ~clear;
	*gpioa_dr = value;
}

static void gpioa_dir_out(uint32_t bits)
{
	*gpioa_ddr = *gpioa_ddr | bits;
}

static void gpioa_dir_in(uint32_t bits)
{
	*gpioa_ddr = *gpioa_ddr & ~bits;
}

static void i2c_release_scl(void)
{
	gpioa_dir_in(GPIOA_SCL);
}

static void i2c_release_sda(void)
{
	gpioa_dir_in(GPIOA_SDA);
}

static int i2c_sda_is_high(void)
{
	return (mmio_read32(GPIOA_EXT) & GPIOA_SDA) != 0;
}

static void i2c_delay(void)
{
#ifdef PCIE_DIAGNOSTICS
	delay_us(4);
#else
	delay_us(1);
#endif
}

static void i2c_sda_low(void)
{
	gpioa_rmw(0, GPIOA_SDA);
	gpioa_dir_out(GPIOA_SDA);
}

static void i2c_sda_high(void)
{
	gpioa_dir_in(GPIOA_SDA);
}

static void i2c_scl_low(void)
{
	gpioa_rmw(0, GPIOA_SCL);
	gpioa_dir_out(GPIOA_SCL);
}

static void i2c_scl_high(void)
{
	gpioa_dir_in(GPIOA_SCL);
}

#ifdef PCIE_DIAGNOSTICS
/* A held-low SDA otherwise looks like ACK at every address. Recover a
 * slave left mid-byte by a reset, using only open-drain clock pulses. */
int gpio_i2c_idle(void)
{
	unsigned int i;

	i2c_release_sda();
	i2c_release_scl();
	i2c_delay();
	for (i = 0; i < 9 && !i2c_sda_is_high(); i++) {
		if (!(mmio_read32(GPIOA_EXT) & GPIOA_SCL))
			return 0;
		i2c_scl_low();
		i2c_delay();
		i2c_scl_high();
		i2c_delay();
	}
	if (i) {
		i2c_scl_low();
		i2c_sda_low();
		i2c_delay();
		i2c_scl_high();
		i2c_delay();
		i2c_sda_high();
		i2c_delay();
	}
	return (mmio_read32(GPIOA_EXT) & (GPIOA_SCL | GPIOA_SDA)) ==
		(GPIOA_SCL | GPIOA_SDA);
}
#endif

static int i2c_start(void)
{
	i2c_sda_high();
	i2c_scl_high();
	i2c_delay();
	i2c_sda_low();
	i2c_delay();
	i2c_scl_low();
	return 0;
}

static int i2c_stop(void)
{
	i2c_sda_low();
	i2c_delay();
	i2c_scl_high();
	i2c_delay();
	i2c_sda_high();
	i2c_delay();
	return 0;
}

static int i2c_write_byte(uint8_t value)
{
	int bit;

	for (bit = 7; bit >= 0; bit--) {
		if (value & (1U << bit))
			i2c_sda_high();
		else
			i2c_sda_low();
		i2c_delay();
		i2c_scl_high();
		i2c_delay();
		i2c_scl_low();
	}
	i2c_sda_high();
	i2c_delay();
	i2c_scl_high();
	i2c_delay();
	if (i2c_sda_is_high()) {
		i2c_scl_low();
		return -1;
	}
	i2c_scl_low();
	return 0;
}

int gpio_i2c_write(uint8_t addr, uint8_t control, const uint8_t *data,
		   unsigned int len)
{
	unsigned int i;

	if (i2c_start())
		return -1;
	if (i2c_write_byte((uint8_t)(addr << 1)) ||
	    i2c_write_byte(control)) {
		i2c_stop();
		return -1;
	}
	for (i = 0; i < len; i++) {
		if (i2c_write_byte(data[i])) {
			i2c_stop();
			return -1;
		}
	}
	return i2c_stop();
}

int i2c1_enable(int on)
{
	unsigned int spins = 10000;

	mmio_write32(I2C1_BASE + DW_IC_ENABLE, on ? 1 : 0);
	while (spins--) {
		if (((mmio_read32(I2C1_BASE + DW_IC_ENABLE_STATUS) & 1) != 0) ==
		    on)
			return 0;
		delay_us(1);
	}
	return -1;
}

static int i2c1_wait_tfnf(void)
{
	unsigned int spins = 10000;

	while (spins--) {
		if (mmio_read32(I2C1_BASE + DW_IC_STATUS) & 0x2)
			return 0;
		delay_us(1);
	}
	return -1;
}

int i2c1_write(uint8_t addr, uint8_t control, const uint8_t *data,
	       unsigned int len)
{
	unsigned int i;
	unsigned int spins;

	/* Alpha OLED shares the SD1 pads with the optional Wi-Fi controller.
	 * Linux may probe that controller even when no card is fitted and
	 * restore the SD1 mux after C906L has started. Reassert the Alpha
	 * I2C1 mux for every transaction; GPIO/PCIe variants never enter this
	 * path, so their Wi-Fi support remains unchanged. */
	setup_i2c1_pins();
	if (i2c1_enable(0))
		return -1;
	mmio_write32(I2C1_BASE + DW_IC_CON, 0x65);
	mmio_write32(I2C1_BASE + DW_IC_TAR, addr);
	if (i2c1_enable(1))
		return -1;
	if (i2c1_wait_tfnf())
		return -1;
	mmio_write32(I2C1_BASE + DW_IC_DATA_CMD, control);
	for (i = 0; i < len; i++) {
		if (i2c1_wait_tfnf())
			return -1;
		mmio_write32(I2C1_BASE + DW_IC_DATA_CMD,
			     data[i] | (i + 1 == len ? (1U << 9) : 0));
	}
	spins = 10000;
	while (spins--) {
		if ((mmio_read32(I2C1_BASE + DW_IC_STATUS) & 0x5) == 0x4)
			break;
		if (mmio_read32(I2C1_BASE + DW_IC_RAW_INTR) & (1U << 6)) {
			(void)mmio_read32(I2C1_BASE + DW_IC_CLR_TX_ABRT);
			return -1;
		}
		delay_us(1);
	}
	if ((mmio_read32(I2C1_BASE + DW_IC_STATUS) & 0x5) != 0x4)
		return -1;
	if (mmio_read32(I2C1_BASE + DW_IC_RAW_INTR) & (1U << 6)) {
		(void)mmio_read32(I2C1_BASE + DW_IC_CLR_TX_ABRT);
		return -1;
	}
	return 0;
}

void gpio_oled_reset(void)
{
	gpioa_dir_out(GPIOA_EN);
	gpioa_rmw(0, GPIOA_EN);
#ifdef PCIE_DIAGNOSTICS
	delay_ms(10);
	gpioa_rmw(GPIOA_EN, 0);
	delay_ms(30);
#else
	delay_ms(1);
	gpioa_rmw(GPIOA_EN, 0);
	delay_ms(5);
#endif
}

void setup_gpio_i2c_pins(void)
{
	mmio_write32(PINMUX_BASE + PINMUX_SCL, 3);
	mmio_write32(PINMUX_BASE + PINMUX_EN, 3);
	mmio_write32(PINMUX_BASE + PINMUX_SDA, 3);
	gpio_oled_reset();
	i2c_release_sda();
	i2c_release_scl();
}

void setup_i2c1_pins(void)
{
	/* Alpha OLED shares I2C1 with the SD1 pads. Save so PCIe Wi-Fi
	 * can get the original mux back if this probe fails.
	 */
	if (!i2c1_pinmux_saved) {
		saved_i2c1_a = mmio_read32(PINMUX_BASE + PINMUX_I2C1_A);
		saved_i2c1_b = mmio_read32(PINMUX_BASE + PINMUX_I2C1_B);
		saved_i2c1_en = mmio_read32(PINMUX_BASE + PINMUX_I2C1_EN);
		i2c1_pinmux_saved = 1;
	}
	mmio_write32(PINMUX_BASE + PINMUX_I2C1_A, 2);
	mmio_write32(PINMUX_BASE + PINMUX_I2C1_B, 2);
	mmio_write32(PINMUX_BASE + PINMUX_I2C1_EN, 3);
}

void restore_i2c1_pins(void)
{
	if (!i2c1_pinmux_saved)
		return;
	mmio_write32(PINMUX_BASE + PINMUX_I2C1_A, saved_i2c1_a);
	mmio_write32(PINMUX_BASE + PINMUX_I2C1_B, saved_i2c1_b);
	mmio_write32(PINMUX_BASE + PINMUX_I2C1_EN, saved_i2c1_en);
}
