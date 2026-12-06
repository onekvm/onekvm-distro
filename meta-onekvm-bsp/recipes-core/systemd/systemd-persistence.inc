# Persistence is independent of CPU architecture and of udev lifetime.
onekvm_install_persistent_seed() {
    install -Dm0644 ${UNPACKDIR}/random-seed.conf \
        ${D}${systemd_system_unitdir}/systemd-random-seed.service.d/20-onekvm-persistent.conf
    install -d ${D}${localstatedir}/lib/systemd
    ln -snf /data/system/random-seed ${D}${localstatedir}/lib/systemd/random-seed
}
