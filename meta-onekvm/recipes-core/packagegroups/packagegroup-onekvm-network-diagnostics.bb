SUMMARY = "Optional OneKVM network diagnostic tools"
DESCRIPTION = "Bandwidth, routing, DNS, packet capture, port and TLS diagnostics. \
Install from the signed feed; not part of the default image."
LICENSE = "GPL-3.0-only"

PACKAGE_ARCH = "${TUNE_PKGARCH}"

inherit packagegroup

do_build[recrdeptask] += "do_package_write_ipk"

RDEPENDS:${PN} = " \
    bind-utils \
    curl \
    ethtool \
    fping \
    iftop \
    iperf2 \
    iperf3 \
    iproute2 \
    iproute2-ss \
    iputils-arping \
    iputils-ping \
    iputils-tracepath \
    mtr \
    netcat-openbsd \
    nmap \
    openssl-bin \
    socat \
    tcpdump \
    traceroute \
"
