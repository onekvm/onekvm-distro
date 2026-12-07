# Images and their marketplace policy follow the same release channel under a
# single domain: preview uses /preview/<product>/<version>, stable uses
# /<product>/<version>.
ONEKVM_RELEASE_CHANNEL ?= "preview"
ONEKVM_FEED_ORIGIN = "https://pkg.onekvm.org"
# Keep mirror origins aligned with the main origin. Unavailable endpoints are
# skipped at runtime while preserving the channel path prefix.
ONEKVM_FEED_MIRROR_ORIGINS ?= "https://pkg.sgp.onekvm.org https://pkg.tyo.onekvm.org"
ONEKVM_FEED_CHANNEL_PREFIX = "${@'preview/' if d.getVar('ONEKVM_RELEASE_CHANNEL') == 'preview' else ''}"
ONEKVM_FEED_PRODUCT ?= "${@d.getVar('MACHINE').removeprefix('onekvm-')}"
ONEKVM_DEFAULT_FEED_URL ?= "${ONEKVM_FEED_ORIGIN}/${ONEKVM_FEED_CHANNEL_PREFIX}${ONEKVM_FEED_PRODUCT}/${DISTRO_VERSION}"
ONEKVM_TRUSTED_FEED_PREFIXES ?= "${ONEKVM_FEED_ORIGIN}/"
ONEKVM_TRUSTED_FEED_PREFIXES:append = " ${@' '.join(origin.rstrip('/') + '/' for origin in (d.getVar('ONEKVM_FEED_MIRROR_ORIGINS') or '').split())}"

python () {
    if d.getVar('ONEKVM_RELEASE_CHANNEL') not in ('preview', 'stable'):
        bb.fatal('ONEKVM_RELEASE_CHANNEL must be preview or stable')
}
