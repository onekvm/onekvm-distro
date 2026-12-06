# Use the release mirror advertised by upstream; retain the common append's
# opt-in socket activation, host-key preservation and musl session accounting.
PV = "2026.94"
SRC_URI:remove = "http://matt.ucc.asn.au/dropbear/releases/dropbear-${PV}.tar.bz2"
SRC_URI:prepend = "https://dropbear.nl/mirror/releases/dropbear-${PV}.tar.bz2 "
SRC_URI[sha256sum] = "e098034a843699200c8c977a991fff73159735bf795d5f72ef672c41a6b1ae81"
