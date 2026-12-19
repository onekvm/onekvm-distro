# Keep the three vendor kernels on the same kernel.org LTS release.
LINUX_VERSION = "6.18.68"
PV = "${LINUX_VERSION}"

SRC_URI = "https://cdn.kernel.org/pub/linux/kernel/v6.x/linux-${LINUX_VERSION}.tar.xz"
SRC_URI[sha256sum] = "9d7f704852de64d324b3583de3c639762895dfb4a00ef788a7109ac6591e340b"

S = "${UNPACKDIR}/linux-${LINUX_VERSION}"
