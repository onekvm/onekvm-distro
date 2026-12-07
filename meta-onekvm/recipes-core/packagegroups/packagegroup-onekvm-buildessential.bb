SUMMARY = "On-device C/C++ build toolchain for OneKVM"
DESCRIPTION = "gcc/g++/make/binutils plus libc/kernel headers, git, zsh, and man. \
Install from the signed feed when compiling on the device; not part of the \
default image."
LICENSE = "GPL-3.0-only"
PR = "r1"

PACKAGE_ARCH = "${TUNE_PKGARCH}"

inherit packagegroup

RDEPENDS:${PN} = "\
    packagegroup-core-buildessential \
    git \
    patch \
    zsh \
    man-db \
    man-pages \
    musl-dev \
    linux-libc-headers-dev \
    bsd-headers-dev \
    libgcc-dev \
"
