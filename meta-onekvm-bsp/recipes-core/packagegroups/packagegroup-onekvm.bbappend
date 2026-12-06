# Runtime utilities and platform-independent integrations for both appliances.
RDEPENDS:${PN}:append:onekvm-low-memory = " \
    onekvm-recovery \
    onekvm-storage-layout \
    onekvm-extension-edid-editor \
    ${VIRTUAL-RUNTIME_onekvm-power-backend} \
    onekvm-kernel-module-tun \
    util-linux \
    procps \
    utmps \
    net-tools \
    htop \
    hdparm \
    coreutils \
    onekvm-package-manager-compat \
    dropbear \
    openssh-sftp-server \
    nfs-utils-mount \
    e2fsprogs-mke2fs \
    f2fs-tools \
    tzdata \
"
