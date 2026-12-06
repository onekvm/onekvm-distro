FILESEXTRAPATHS:prepend := "${THISDIR}/files:"

SRC_URI:append = " file://unzip.cfg file://timeout.cfg"

inherit utmps-client

UTMPS_RUNTIME_DEPENDS = "0"

SRC_URI:append:libc-musl = " \
    file://0001-Avoid-redefined-warnings-when-building-with-utmps.patch \
    file://utmps.cfg \
"

PR:append:libc-musl = ".utmps0"
INSANE_SKIP:${PN}-ptest:append:libc-musl = " buildpaths"

# busybox do_compile unsets LDFLAGS. Use shared libutmps via -l names.
EXTRA_OEMAKE:append:libc-musl = " CONFIG_EXTRA_LDLIBS='utmps skarnet'"
