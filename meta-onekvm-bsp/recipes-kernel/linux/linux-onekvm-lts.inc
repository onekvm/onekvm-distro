# Keep the three vendor kernels on the same kernel.org LTS release.
LINUX_VERSION = "6.18.70"
PV = "${LINUX_VERSION}"

SRC_URI = "https://cdn.kernel.org/pub/linux/kernel/v6.x/linux-${LINUX_VERSION}.tar.xz"
SRC_URI[sha256sum] = "92226180b2aebb92a50e71842f84d94d032ac5bbca38adbb9fd975ddeba4c31c"

S = "${UNPACKDIR}/linux-${LINUX_VERSION}"
