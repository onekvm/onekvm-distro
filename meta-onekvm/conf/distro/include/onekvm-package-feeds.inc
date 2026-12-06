# Images and their marketplace policy follow the same release channel.
ONEKVM_RELEASE_CHANNEL ?= "preview"
ONEKVM_FEED_ORIGIN = "${@{'preview': 'https://pkg-dev.onekvm.org', 'stable': 'https://pkg.onekvm.org'}.get(d.getVar('ONEKVM_RELEASE_CHANNEL'), '')}"
# Keep mirror origins in the same channel. Unavailable endpoints are skipped at runtime.
ONEKVM_FEED_MIRROR_ORIGINS ?= "${@{'preview': 'https://pkg-dev.sgp.onekvm.org https://pkg-dev.tyo.onekvm.org', 'stable': 'https://pkg.sgp.onekvm.org https://pkg.tyo.onekvm.org'}.get(d.getVar('ONEKVM_RELEASE_CHANNEL'), '')}"
ONEKVM_FEED_PRODUCT ?= "${@d.getVar('MACHINE').removeprefix('onekvm-')}"
ONEKVM_DEFAULT_FEED_URL ?= "${ONEKVM_FEED_ORIGIN}/${ONEKVM_FEED_PRODUCT}/${DISTRO_VERSION}"
ONEKVM_TRUSTED_FEED_PREFIXES ?= "${ONEKVM_FEED_ORIGIN}/"
ONEKVM_TRUSTED_FEED_PREFIXES:append = " ${@' '.join(origin.rstrip('/') + '/' for origin in (d.getVar('ONEKVM_FEED_MIRROR_ORIGINS') or '').split())}"

python () {
    if d.getVar('ONEKVM_RELEASE_CHANNEL') not in ('preview', 'stable'):
        bb.fatal('ONEKVM_RELEASE_CHANNEL must be preview or stable')
}
