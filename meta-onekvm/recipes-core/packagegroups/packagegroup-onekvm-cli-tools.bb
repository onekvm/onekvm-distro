SUMMARY = "Common CLI and debugging tools for OneKVM"
DESCRIPTION = "Everyday shell utilities (editors, archive, network, process, \
hardware probes). Install from the signed feed; not part of the default image."
LICENSE = "MIT"
PR = "r3"

PACKAGE_ARCH = "${TUNE_PKGARCH}"

inherit packagegroup

# Building this optional group must also emit IPKs for indirect dependencies.
do_build[recrdeptask] += "do_package_write_ipk"

RDEPENDS:${PN} = "\
    bash \
    zsh \
    tmux \
    tree \
    vim \
    nano \
    less \
    which \
    findutils \
    grep \
    sed \
    gawk \
    diffutils \
    patch \
    tar \
    gzip \
    bzip2 \
    xz \
    unzip \
    file \
    rsync \
    curl \
    wget \
    git \
    htop \
    btop \
    lsof \
    strace \
    tcpdump \
    ethtool \
    iputils-ping \
    bind-utils \
    usbutils \
    pciutils \
    i2c-tools \
    jq \
    yq \
    dasel \
    ripgrep \
    fd-find \
    sysstat \
    socat \
    iperf3 \
    mtr \
    inotify-tools \
    sqlite3 \
    zstd \
    fio \
    stress-ng \
    dtc \
    evtest \
    v4l-utils \
    media-ctl \
    ffmpeg \
    libinput-bin \
    procps \
    psmisc \
    coreutils \
    util-linux \
    openssh-sftp \
"
