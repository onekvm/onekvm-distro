# Shared OneKVM appliance policy; opt in through onekvm-low-memory.inc.
require ${THISDIR}/systemd-persistence.inc
require ${THISDIR}/systemd-low-memory-boot.inc
require ${THISDIR}/systemd-single-core-boot.inc

# Opt-in policy shared by NanoKVM and NanoKVM Pro.
FILESEXTRAPATHS:prepend:onekvm-low-memory := "${THISDIR}/systemd:"

# Keep machined and importd for systemd-nspawn and machinectl. Serial-console
# generation remains a machine choice, separate from the memory profile.
PACKAGECONFIG:remove:onekvm-low-memory = " \
    acl \
    backlight \
    binfmt \
    coredump \
    hibernate \
    ima \
    logind \
    pam \
    quotacheck \
    vconsole \
    wheel-group \
"

# The low-memory images leave these out (BAD_RECOMMENDATIONS). Drop them from
# the package as well, or an opkg upgrade on the device installs them.
RRECOMMENDS:${PN}:remove:onekvm-low-memory = "${PN}-mime udev-hwdb"

SRC_URI:append:onekvm-low-memory = " \
    file://journald-memory.conf \
    file://journald-memory-limit.conf \
    file://00-onekvm-low-memory.preset \
    file://random-seed.conf \
    file://systemd-networkd.service \
    file://systemd-resolved.service \
    file://systemd-resolved-memory.conf \
    file://resolved-daemon.conf \
    file://systemd-network-generator.conf \
    file://zz-no-import-credential.conf \
    file://onekvm-udev-coldplug.service \
    file://onekvm-udev.target \
    file://50-onekvm-udev-part-of.conf \
    file://30-onekvm-udev-coldplug.conf \
"

# Journal files are a quarter of the runtime limit. The journald cgroup is
# charged for the tmpfs pages, so its limits keep 6 and 7 MiB above them.
ONEKVM_JOURNAL_RUNTIME_MB ??= "4"
ONEKVM_JOURNAL_FILE_KB = "${@int(d.getVar('ONEKVM_JOURNAL_RUNTIME_MB')) * 256}"
ONEKVM_JOURNAL_MEMORY_HIGH_MB = "${@int(d.getVar('ONEKVM_JOURNAL_RUNTIME_MB')) + 6}"
ONEKVM_JOURNAL_MEMORY_MAX_MB = "${@int(d.getVar('ONEKVM_JOURNAL_RUNTIME_MB')) + 7}"

do_install:append:onekvm-low-memory() {
    onekvm_install_persistent_seed
    onekvm_install_low_memory_boot

    install -d ${D}${sysconfdir}/systemd/journald.conf.d
    install -m 0644 ${UNPACKDIR}/journald-memory.conf \
        ${D}${sysconfdir}/systemd/journald.conf.d/20-onekvm-memory.conf
    sed -i -e 's/@RUNTIME_MAX_USE@/${ONEKVM_JOURNAL_RUNTIME_MB}M/' \
        -e 's/@RUNTIME_MAX_FILE_SIZE@/${ONEKVM_JOURNAL_FILE_KB}K/' \
        ${D}${sysconfdir}/systemd/journald.conf.d/20-onekvm-memory.conf

    install -d ${D}${systemd_system_unitdir}/systemd-journald.service.d
    install -m 0644 ${UNPACKDIR}/journald-memory-limit.conf \
        ${D}${systemd_system_unitdir}/systemd-journald.service.d/20-onekvm-memory-limit.conf
    sed -i -e 's/@MEMORY_HIGH@/${ONEKVM_JOURNAL_MEMORY_HIGH_MB}M/' \
        -e 's/@MEMORY_MAX@/${ONEKVM_JOURNAL_MEMORY_MAX_MB}M/' \
        ${D}${systemd_system_unitdir}/systemd-journald.service.d/20-onekvm-memory-limit.conf

    install -Dm0644 ${UNPACKDIR}/00-onekvm-low-memory.preset \
        ${D}${systemd_unitdir}/system-preset/00-onekvm-low-memory.preset
    rm -f \
        ${D}${systemd_system_unitdir}/multi-user.target.wants/systemd-logind.service \
        ${D}${systemd_system_unitdir}/sockets.target.wants/systemd-journald-audit.socket \
        ${D}${systemd_system_unitdir}/systemd-journald.service.wants/systemd-journald-audit.socket
}

FILES:${PN}:append:onekvm-low-memory = " \
    ${sysconfdir}/systemd/journald.conf.d \
    ${systemd_system_unitdir}/systemd-journald.service.d \
    ${systemd_unitdir}/system-preset/00-onekvm-low-memory.preset \
    ${systemd_system_unitdir}/systemd-random-seed.service.d \
    ${localstatedir}/lib/systemd/random-seed \
    ${sysconfdir}/systemd/resolved.conf.d/00-onekvm-low-memory.conf \
    ${systemd_system_unitdir}/*.d/zz-no-import-credential.conf \
    ${systemd_system_unitdir}/systemd-network-generator.service.d/30-onekvm-cmdline.conf \
    ${systemd_system_unitdir}/systemd-resolved.service.d/20-onekvm-memory.conf \
    ${systemd_system_unitdir}/multi-user.target.wants/systemd-resolved.service \
    ${systemd_system_unitdir}/multi-user.target.wants/systemd-timesyncd.service \
    ${systemd_system_unitdir}/onekvm-network-config-prepare.service.d/30-onekvm-udev-coldplug.conf \
    ${systemd_system_unitdir}/*udev*.service.d/50-onekvm-udev-part-of.conf \
    ${systemd_system_unitdir}/*udev*.socket.d/50-onekvm-udev-part-of.conf \
    ${systemd_system_unitdir}/onekvm-udev-coldplug.service \
    ${systemd_system_unitdir}/onekvm-udev.target \
"
