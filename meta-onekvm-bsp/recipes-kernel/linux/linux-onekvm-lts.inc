# Keep the three vendor kernels on the same kernel.org LTS release.
LINUX_VERSION = "6.18.67"
PV = "${LINUX_VERSION}"

SRC_URI = "https://cdn.kernel.org/pub/linux/kernel/v6.x/linux-${LINUX_VERSION}.tar.xz"
SRC_URI[sha256sum] = "5101aecb9198c8153f6915b5f5186333b8e5f01b7f19ae465f39c14dc3a0a54c"

S = "${UNPACKDIR}/linux-${LINUX_VERSION}"
