# Same upstream RAUC as the running system; offline verification/extraction
# does not need its D-Bus service, HTTP client, streaming or JSON dependencies.
require recipes-core/rauc/rauc.inc
require recipes-core/rauc/rauc-1.15.2.inc
S = "${UNPACKDIR}/rauc-${PV}"
PACKAGECONFIG = "nocreate"
COMPATIBLE_MACHINE = "^(onekvm-nanokvm|onekvm-nanokvm-pro|onekvm-nanokvm-go|onekvm-picokvm)$"
