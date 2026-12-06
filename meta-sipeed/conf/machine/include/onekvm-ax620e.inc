# Axera AX620E family: AX630C (NanoKVM Pro) and AX620Q (NanoKVM Go).
# Cortex-A53 userspace, the shared Linux 6.18 kernel and the boot drivers
# both boards need. The machine configuration adds its SoC override.
require conf/machine/include/arm/armv8a/tune-cortexa53.inc
require conf/machine/include/onekvm-low-memory.inc
require conf/machine/include/onekvm-with-screen.inc

MACHINEOVERRIDES =. "ax620e:"

# Userspace package architecture, see docs/en/package-architectures.md. The SoC
# override keeps native and SDK recipes, which clear MACHINEOVERRIDES, on
# OE's own names.
ARMPKGARCH:tune-cortexa53:ax620e = "aarch64_cortex-a53"
PACKAGE_EXTRA_ARCHS:append:ax620e = " ${TUNE_PKGARCH}"
# The remote screen uses the ARM-optimized OpenH264 library.
LICENSE_FLAGS_ACCEPTED:append:ax620e = " commercial_openh264"

# Tune Rust for the Cortex-A53. LLVM's CPU preset also enables optional
# AES/SHA instructions absent from these SoCs, so disable them explicitly.
# Keep the distro's C/C++ hardening and linker security flags unchanged.
RUSTFLAGS:append:class-target = " -C target-cpu=cortex-a53 -C target-feature=-aes,-sha2 -C link-arg=-Wl,--fix-cortex-a53-843419"
# Cortex-A53 r0p4 is affected by erratum 843419. GCC's CPU selection does
# not enable the linker workaround; apply it to target userspace links,
# including Rust's OE linker wrapper, without changing native build tools.
# The Rust link argument above also makes Cargo invalidate cached links.
TARGET_LDFLAGS:append:class-target = " -Wl,--fix-cortex-a53-843419"
# Kernel code must keep ARM64's general-register-only ABI. Tune instruction
# scheduling for A53 without enabling optional ISA extensions or SIMD.
TARGET_CC_KERNEL_ARCH = "-mtune=cortex-a53"

# onekvm-npu backend: the open AX630C NPU driver from osdrv-ax620e.
ONEKVM_NPU_BACKENDS ?= "ax"

PREFERRED_PROVIDER_virtual/kernel = "linux-ax620e"
PREFERRED_VERSION_linux-ax620e = "6.18%"
KERNEL_IMAGETYPE = "Image"

# One place for the AX620E kernel source revision. The recipe fetches it and
# the release string carries its short hash (6.18.57-onekvm-<hash>). Only the
# kernel recipe reads it while parsing; module recipes take the release from
# the built kernel. When linux-6.18-ax620e is a debug worktree, scripts/kas.sh
# sets ONEKVM_AX620E_KERNEL_REV for the kernel recipe through
# onekvm-debug-revision.bbclass.
ONEKVM_AX620E_SRCREV = "9c99e19b2299e4129ffec68899e882c443d7dd60"
ONEKVM_AX620E_KERNEL_REV ?= "${@d.getVar('ONEKVM_AX620E_SRCREV')[:7]}"
KERNEL_LOCALVERSION = "-onekvm-${ONEKVM_AX620E_KERNEL_REV}"

# USB host disks without linking unused SCSI into Image, and the public
# EIP-130 engine exported through the standard Linux Crypto API.
MACHINE_ESSENTIAL_EXTRA_RDEPENDS += "kernel-module-usb-storage kernel-module-sd-mod kernel-module-axera-eip130 axera-eip130-firmware"
