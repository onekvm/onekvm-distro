/* SPDX-License-Identifier: GPL-2.0-only */
#include "cvirtos.h"

#define UART0_BASE 0x04140000UL
#define UART_LSR   0x14
#define C906_L1_CACHE_BYTES 64UL

/* Linux maps the IPC windows as device memory, while the C906L reaches the
 * same DDR through its normal cacheable mapping.  A RISC-V fence orders
 * accesses but does not invalidate or write back the C906 D-cache. */
void c906_dcache_invalidate_range(uintptr_t start, size_t size)
{
	uintptr_t address = start & ~(C906_L1_CACHE_BYTES - 1U);
	uintptr_t end = (start + size + C906_L1_CACHE_BYTES - 1U) &
		~(C906_L1_CACHE_BYTES - 1U);

	for (; address < end; address += C906_L1_CACHE_BYTES) {
		register uintptr_t cache_address __asm__("a0") = address;

		/* dcache.ipa a0 */
		__asm__ volatile(".long 0x02a5000b"
				 : : "r"(cache_address) : "memory");
	}
	/* sync.s */
	__asm__ volatile(".long 0x0190000b" ::: "memory");
}

void c906_dcache_clean_range(uintptr_t start, size_t size)
{
	uintptr_t address = start & ~(C906_L1_CACHE_BYTES - 1U);
	uintptr_t end = (start + size + C906_L1_CACHE_BYTES - 1U) &
		~(C906_L1_CACHE_BYTES - 1U);

	for (; address < end; address += C906_L1_CACHE_BYTES) {
		register uintptr_t cache_address __asm__("a0") = address;

		/* dcache.cpa a0 */
		__asm__ volatile(".long 0x0295000b"
				 : : "r"(cache_address) : "memory");
	}
	/* sync.s */
	__asm__ volatile(".long 0x0190000b" ::: "memory");
}

uint64_t rdtime64(void)
{
	uint64_t now;

	__asm__ volatile("rdtime %0" : "=r"(now));
	return now;
}

void mmio_write32(unsigned long addr, uint32_t value)
{
	*(volatile uint32_t *)addr = value;
}

uint32_t mmio_read32(unsigned long addr)
{
	return *(volatile uint32_t *)addr;
}

void uart_putc(char ch)
{
	unsigned int spins = 10000;

	if (ch == '\n')
		uart_putc('\r');
	/* C906L may not own UART0. Never block OLED init on THRE. */
	while (spins && (mmio_read32(UART0_BASE + UART_LSR) & 0x20) == 0)
		spins--;
	if (!spins)
		return;
	mmio_write32(UART0_BASE, (uint32_t)(uint8_t)ch);
}

void uart_puts(const char *s)
{
	while (*s)
		uart_putc(*s++);
}

void uart_hex(uint32_t value)
{
	static const char digits[] = "0123456789abcdef";
	int i;

	uart_puts("0x");
	for (i = 28; i >= 0; i -= 4)
		uart_putc(digits[(value >> i) & 0xf]);
}

void delay_us(unsigned int us)
{
	uint64_t start, now, need;
	unsigned int spins;

	if (us == 0)
		return;
	__asm__ volatile("rdtime %0" : "=r"(start));
	need = (uint64_t)us * 25U;
	__asm__ volatile("rdtime %0" : "=r"(now));
	if (now == start) {
		/* ~1 us per 800 nops on a 700 MHz C906L if rdtime is dead. */
		spins = us * 800U;
		while (spins--)
			__asm__ volatile("nop");
		return;
	}
	do {
		__asm__ volatile("rdtime %0" : "=r"(now));
	} while ((now - start) < need);
}

void delay_ms(unsigned int ms)
{
	while (ms--)
		delay_us(1000);
}

void memcpy_u8(uint8_t *dst, const uint8_t *src, unsigned int n)
{
	while (n--)
		*dst++ = *src++;
}

void memset_u8(uint8_t *dst, uint8_t v, unsigned int n)
{
	while (n--)
		*dst++ = v;
}

int memcmp_u8(const uint8_t *a, const uint8_t *b, unsigned int n)
{
	while (n--) {
		if (*a != *b)
			return 1;
		a++;
		b++;
	}
	return 0;
}
