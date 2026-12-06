	.section .vectors, "ax"
	.globl _start
	.type _start, @function
_start:
	/* C906L is a separate core; do not park on mhartid. */
	li t0, 0
	li t1, 0
	li t2, 0
	li t3, 0
	li t4, 0
	li t5, 0
	li t6, 0
	csrw mie, zero
	csrw mip, zero

	/* Match the vendor BL2 cache setup.  The C906L reset path otherwise
	 * enters this payload with both caches disabled, making GHASH run from
	 * uncached DDR. */
	li t0, 0x33
	csrc 0x7c2, t0
	li t0, 0x11
	csrs 0x7c2, t0
	li t0, 0x1
	csrs 0x7c1, t0
	li t0, 0x33
	csrc 0x7c2, t0
	li t0, 0x12
	csrs 0x7c2, t0
	li t0, 0x2
	csrs 0x7c1, t0

	la sp, _stack_top

	la a0, _bss_start
	la a1, _bss_end
1:
	bgeu a0, a1, 2f
	sd zero, 0(a0)
	addi a0, a0, 8
	j 1b
2:
	fence
	fence.i
	li a0, 0
	li a1, 0
	li a2, 0
	jal main
3:
	wfi
	j 3b
