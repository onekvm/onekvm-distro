SUMMARY = "glibc compatibility layer for musl"
DESCRIPTION = "Loader stub and libgcompat so a dynamically linked glibc \
binary can start on musl. This is not a full glibc: C++ runtimes, NSS, and \
iconv still need their own glibc libraries."
HOMEPAGE = "https://git.adelielinux.org/adelie/gcompat"
LICENSE = "NCSA"
LIC_FILES_CHKSUM = "file://LICENSE;md5=802b1aed7330d90086be4de63a3188e3"
PR = "r1"

SRC_URI = "https://git.adelielinux.org/adelie/gcompat/-/archive/${PV}/gcompat-${PV}.tar.gz"
SRC_URI[sha256sum] = "82e56d2ecda3f11a93efe61001394a6e5db39c91127d0812d7ad5b0bda558010"

S = "${UNPACKDIR}/gcompat-${PV}"
B = "${S}"

COMPATIBLE_HOST = ".*-musl.*"

DEPENDS = "libucontext musl-obstack"

inherit pkgconfig

# Keep the opkg name gcompat. The debian library rename would publish this
# as libgcompat0.
DEBIAN_NOAUTONAME:${PN} = "1"
PACKAGES = "${PN}-dbg ${PN}"

# Runtime paths stay /lib/... so the glibc PT_INTERP and the preloaded
# library resolve through the /lib -> usr/lib link. Files are installed
# into ${base_libdir}, which is /usr/lib on the merged layout.
GLIBC_LOADER_NAME:aarch64 = "ld-linux-aarch64.so.1"
GLIBC_LOADER_NAME:arm = "ld-linux-armhf.so.3"
GLIBC_LOADER_NAME:riscv64 = "ld-linux-riscv64-lp64d.so.1"
GLIBC_LOADER_NAME:x86-64 = "ld-linux-x86-64.so.2"

MUSL_LINKER_ARCH = "${TARGET_ARCH}"
MUSL_LINKER_ARCH:arm = "${@'armhf' if d.getVar('TARGET_FPU') == 'hard' else 'arm'}"

# 64-bit glibc binaries may name the interpreter under /lib64.
GCOMPAT_LIB64 = "0"
GCOMPAT_LIB64:aarch64 = "1"
GCOMPAT_LIB64:riscv64 = "1"
GCOMPAT_LIB64:x86-64 = "1"

EXTRA_OEMAKE = "\
    LINKER_PATH=/lib/ld-musl-${MUSL_LINKER_ARCH}.so.1 \
    LOADER_NAME=${GLIBC_LOADER_NAME} \
    LIBGCOMPAT_PATH=/lib/libgcompat.so.0 \
    WITH_LIBUCONTEXT=1 \
    WITH_OBSTACK=musl-obstack \
"

do_configure[noexec] = "1"

do_compile() {
    if [ -z "${GLIBC_LOADER_NAME}" ]; then
        bbfatal "gcompat has no glibc loader name for TARGET_ARCH=${TARGET_ARCH}"
    fi
    oe_runmake
}

do_install() {
    install -d ${D}${base_libdir}
    install -m 0755 ${B}/libgcompat.so.0 ${D}${base_libdir}/libgcompat.so.0
    install -m 0755 ${B}/${GLIBC_LOADER_NAME} ${D}${base_libdir}/${GLIBC_LOADER_NAME}
    for soname in libc.so.6 libcrypt.so.1 libm.so.6 libpthread.so.0 \
        libresolv.so.2 librt.so.1 libutil.so.1; do
        ln -s libgcompat.so.0 ${D}${base_libdir}/${soname}
    done
    if [ "${GCOMPAT_LIB64}" = "1" ]; then
        install -d ${D}/lib64
        ln -s ../lib/${GLIBC_LOADER_NAME} ${D}/lib64/${GLIBC_LOADER_NAME}
    fi
}

FILES:${PN} += "${base_libdir} /lib64"
INSANE_SKIP:${PN} += "dev-so"
