CROSS_COMPILE ?= riscv64-unknown-linux-gnu-
CC      ?= $(CROSS_COMPILE)gcc
OBJCOPY ?= $(CROSS_COMPILE)objcopy
ARCH_FLAGS ?= -march=rv64imafdc_zicsr_zifencei -mabi=lp64d -mcmodel=medany
CFLAGS  ?= -Os -ffreestanding -fno-stack-protector -fno-builtin -Wall -Wextra
CPPFLAGS ?= -Iinclude
LDFLAGS ?= -nostdlib -Wl,--build-id=none -Wl,-Tsrc/link.ld

OBJS = src/start.o src/util.o src/ghash.o src/i2c.o src/oled.o src/canvas.o src/draw.o src/main.o

ifeq ($(PCIE_DIAGNOSTICS),1)
CPPFLAGS += -DPCIE_DIAGNOSTICS
# A raw C906L image has no dynamic loader, even on PIE-default toolchains.
CFLAGS += -fno-pie -fno-pic
LDFLAGS += -static -no-pie
OBJS += src/diagnostic.o
endif

all: cvirtos.bin

src/%.o: src/%.c include/cvirtos.h include/onekvm_oled_ipc.h include/onekvm_ghash_ipc.h
	$(CC) $(ARCH_FLAGS) $(CPPFLAGS) $(CFLAGS) -c -o $@ $<

src/draw.o: src/boot_cube.oan.h src/boot_pcie.oan.h

src/start.o: src/start.S
	$(CC) $(ARCH_FLAGS) $(CPPFLAGS) $(CFLAGS) -c -o $@ $<

onekvm_cvirtos.elf: $(OBJS) src/link.ld
	$(CC) $(ARCH_FLAGS) $(CFLAGS) $(LDFLAGS) -o $@ $(OBJS)

cvirtos.bin: onekvm_cvirtos.elf
	$(OBJCOPY) -O binary $< $@

clean:
	rm -f $(OBJS) onekvm_cvirtos.elf cvirtos.bin

.PHONY: all clean
