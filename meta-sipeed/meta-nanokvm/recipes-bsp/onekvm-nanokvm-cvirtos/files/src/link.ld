OUTPUT_ARCH(riscv)
ENTRY(_start)

MEMORY
{
	/* Leave 0x8ffe0000-0x8ffeffff for the Linux/C906L GHASH IPC. */
	RAM (rwx) : ORIGIN = 0x8FE00000, LENGTH = 0x001E0000
}

SECTIONS
{
	.text : {
		KEEP(*(.vectors))
		*(.text .text.*)
	} > RAM

	.rodata : {
		*(.rodata .rodata.*)
		*(.srodata .srodata.*)
	} > RAM

	.data : {
		*(.data .data.*)
		*(.sdata .sdata.*)
	} > RAM

	.bss (NOLOAD) : {
		. = ALIGN(8);
		_bss_start = .;
		*(.bss .bss.*)
		*(.sbss .sbss.*)
		*(COMMON)
		. = ALIGN(8);
		_bss_end = .;
	} > RAM

	.stack (NOLOAD) : {
		. = ALIGN(16);
		. += 0x4000;
		_stack_top = .;
	} > RAM

	/DISCARD/ : {
		*(.comment)
		*(.note*)
		*(.eh_frame*)
	}
}
