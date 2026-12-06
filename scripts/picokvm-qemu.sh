#!/bin/sh
# Boot the PicoKVM linux-rv1106 zImage on QEMU virt (Cortex-A7).
#
# This is not an RV1106 SoC model. Upstream QEMU has no Rockchip RV1106
# machine. Do not pass rv1106-luckfox-pico.dtb: virt generates its own
# PL011 at 0x09000000 (ttyAMA0). The same zImage works because
# multi_v7_defconfig already has CONFIG_ARCH_VIRT and PL011 console.

set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
REPO_DIR=$(CDPATH= cd -- "$SCRIPT_DIR/.." && pwd)
OE_DIR=${OE_DIR:-$REPO_DIR/.oe}
DEPLOY=${PICOKVM_DEPLOY:-$OE_DIR/build-picokvm/tmp/deploy/images/onekvm-picokvm}
ZIMG=${PICOKVM_ZIMAGE:-$DEPLOY/zImage}

usage() {
	cat <<'EOF'
Boot the PicoKVM 6.18 zImage on QEMU virt (Cortex-A7).

  picokvm-qemu.sh            interactive serial (Ctrl-A x to quit)
  picokvm-qemu.sh --smoke    panic=1, exit after no-rootfs (or 90s)

This does not emulate RV1106 UART/clk/pinctrl. Kernel-only builds have
no rootfs, so a VFS panic after ttyAMA0 is the expected smoke result.
EOF
}

find_qemu() {
	if [ -n "${QEMU:-}" ]; then
		printf '%s\n' "$QEMU"
		return 0
	fi
	if command -v qemu-system-arm >/dev/null 2>&1; then
		command -v qemu-system-arm
		return 0
	fi
	# qemu-helper-native from the x86 kas build
	for q in "$OE_DIR"/build/tmp/work/x86_64-linux/qemu-helper-native/*/recipe-sysroot-native/usr/bin/qemu-system-arm; do
		if [ -x "$q" ]; then
			printf '%s\n' "$q"
			return 0
		fi
	done
	echo "qemu-system-arm not found (install it, or build x86 so qemu-helper-native exists)" >&2
	exit 1
}

SMOKE=0
case "${1:-}" in
	-h|--help)
		usage
		exit 0
		;;
	--smoke)
		SMOKE=1
		;;
	"")
		;;
	*)
		echo "unknown arg: $1" >&2
		usage >&2
		exit 2
		;;
esac

if [ ! -e "$ZIMG" ]; then
	echo "missing kernel: $ZIMG (make build kernel)" >&2
	exit 1
fi

QEMU=$(find_qemu)
export QEMU_AUDIO_DRV=none

APPEND='console=ttyAMA0,115200 earlycon=pl011,0x9000000 ignore_loglevel'
set -- \
	-M virt \
	-cpu cortex-a7 \
	-m 256 \
	-kernel "$ZIMG" \
	-display none \
	-no-reboot

if [ "$SMOKE" = 1 ]; then
	timeout -k 3 90 "$QEMU" "$@" \
		-serial stdio \
		-monitor none \
		-append "$APPEND panic=1" \
		</dev/null
	exit $?
fi

exec "$QEMU" "$@" \
	-serial mon:stdio \
	-append "$APPEND"
