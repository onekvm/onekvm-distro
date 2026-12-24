# Keep the three vendor kernels on the same kernel.org LTS release.
LINUX_VERSION = "6.18.71"
PV = "${LINUX_VERSION}"

SRC_URI = "https://cdn.kernel.org/pub/linux/kernel/v6.x/linux-${LINUX_VERSION}.tar.xz"
SRC_URI[sha256sum] = "d11c81147c62c5e79497a5b21c53e157cc76ffca768b677f52d8433664896536"

S = "${UNPACKDIR}/linux-${LINUX_VERSION}"
