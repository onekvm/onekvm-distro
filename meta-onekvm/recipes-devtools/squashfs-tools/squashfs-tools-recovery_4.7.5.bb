# Recovery extracts the gzip outer filesystem of our signed RAUC bundles.
# Root squashfs files are opaque payloads; their codecs are handled by Linux.
require recipes-devtools/squashfs-tools/squashfs-tools_4.7.5.bb
SRC_URI = "git://github.com/plougher/squashfs-tools.git;protocol=https;branch=master;tag=${PV};destsuffix=squashfs-tools-${PV}"
S = "${UNPACKDIR}/squashfs-tools-${PV}"
PACKAGECONFIG = "gzip xattr"
COMPATIBLE_MACHINE = "^(onekvm-nanokvm|onekvm-nanokvm-pro|onekvm-nanokvm-go|onekvm-picokvm)$"
