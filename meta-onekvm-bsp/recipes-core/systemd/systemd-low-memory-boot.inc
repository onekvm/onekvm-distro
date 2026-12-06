# Fixed appliances do not need a resident udev listener after initialization.
# A caller needing continuous hotplug starts onekvm-udev.target explicitly.
# By default every device is enumerated once after module loading; machines
# that know which subsystems need udev narrow these in their own layer.
# --settle keeps the oneshot running until udevd has processed the events:
# udevd stops as soon as the oneshot exits, and a link whose event it drops
# stays "pending" in networkd, without its .link MAC or any address.
ONEKVM_UDEV_COLDPLUG_AFTER:onekvm-low-memory = "systemd-modules-load.service"
ONEKVM_UDEV_COLDPLUG_ARGS:onekvm-low-memory = "--type=devices --action=add --settle"
ONEKVM_UDEV_SUBSYSTEM_TRIGGER:onekvm-low-memory = "ExecStart=/usr/bin/udevadm trigger --type=subsystems --action=add"

onekvm_install_low_memory_boot() {
    # This profile clears udev credential imports below and ships its rules in
    # the image. Do not run an empty credential loader before starting udevd.
    # Coldplug only triggers selected subsystems. Resolve rule owners/groups
    # when a rule matches, including when persistent hotplug is requested,
    # instead of resolving names in every installed rule at daemon startup.
    sed -i \
        -e '/^Wants=systemd-udev-load-credentials.service$/d' \
        -e 's|^ExecStart=/usr/lib/systemd/systemd-udevd$|& --resolve-names=late|' \
        ${D}${systemd_system_unitdir}/systemd-udevd.service
    rm -f \
        ${D}${systemd_system_unitdir}/sysinit.target.wants/systemd-udev-load-credentials.service \
        ${D}${sysconfdir}/systemd/system/sysinit.target.wants/systemd-udev-load-credentials.service

    # Without runtime sysusers, both /dev passes use the same static users.
    # Keep the strict pass and order it directly after the kmod node list.
    # Leave the two-pass upstream sequence intact when sysusers is built.
    if [ ! -f ${D}${systemd_system_unitdir}/systemd-sysusers.service ]; then
        sed -i \
            -e 's/^After=systemd-tmpfiles-setup-dev-early.service$/After=kmod-static-nodes.service/' \
            ${D}${systemd_system_unitdir}/systemd-tmpfiles-setup-dev.service
        rm -f \
            ${D}${systemd_system_unitdir}/sysinit.target.wants/systemd-tmpfiles-setup-dev-early.service \
            ${D}${sysconfdir}/systemd/system/sysinit.target.wants/systemd-tmpfiles-setup-dev-early.service
    fi

    # OE's volatile symlinks replace these upstream tmpfiles declarations.
    sed -i -e '/^d[[:space:]][[:space:]]*\/run\/lock[[:space:]]/d' \
        ${D}${nonarch_libdir}/tmpfiles.d/legacy.conf
    sed -i -e '/^q[[:space:]][[:space:]]*\/var\/tmp[[:space:]]/d' \
        ${D}${nonarch_libdir}/tmpfiles.d/tmp.conf
    sed -i -e '/^d[[:space:]][[:space:]]*\/var\/log[[:space:]]/d' \
        ${D}${nonarch_libdir}/tmpfiles.d/var.conf

    # Single authoritative copies replace the older /etc overrides in the
    # NanoKVM boot-tuning package. Keep their asynchronous startup behavior.
    for unit in systemd-networkd.service systemd-resolved.service; do
        install -m 0644 ${UNPACKDIR}/$unit ${D}${systemd_system_unitdir}/$unit
    done
    install -Dm0644 ${UNPACKDIR}/systemd-resolved-memory.conf \
        ${D}${systemd_system_unitdir}/systemd-resolved.service.d/20-onekvm-memory.conf
    install -Dm0644 ${UNPACKDIR}/resolved-daemon.conf \
        ${D}${sysconfdir}/systemd/resolved.conf.d/00-onekvm-low-memory.conf

    # systemd 261 installs resolved and timesyncd in sysinit.target and keeps
    # Before=sysinit.target in their unit definitions. NanoKVM also starts
    # networkd's resolve-hook socket early; ordering timesyncd after networkd
    # then creates a cycle through network-pre.target and ip6tables.service.
    # These services are optional boot helpers, so keep them out of sysinit
    # and let them start with the rest of the network stack.
    for unit in systemd-resolved.service systemd-timesyncd.service; do
        if [ -f ${D}${systemd_system_unitdir}/$unit ]; then
            sed -i \
                -e 's/Before=sysinit.target /Before=/' \
                -e 's/Before=time-set.target sysinit.target /Before=time-set.target /' \
                ${D}${systemd_system_unitdir}/$unit
        fi
    done
    install -d ${D}${systemd_system_unitdir}/multi-user.target.wants
    for unit in systemd-resolved.service systemd-timesyncd.service; do
        rm -f \
            ${D}${systemd_system_unitdir}/sysinit.target.wants/$unit \
            ${D}${sysconfdir}/systemd/system/sysinit.target.wants/$unit
        ln -snf ../$unit \
            ${D}${systemd_system_unitdir}/multi-user.target.wants/$unit
    done

    # Do not add an After=systemd-networkd dependency here: networkd owns the
    # resolve-hook socket and is itself ordered around network-pre.target.
    install -Dm0644 ${UNPACKDIR}/systemd-network-generator.conf \
        ${D}${systemd_system_unitdir}/systemd-network-generator.service.d/30-onekvm-cmdline.conf
    for unit in \
        systemd-journald.service systemd-sysctl.service \
        systemd-tmpfiles-setup.service systemd-tmpfiles-setup-dev.service \
        systemd-tmpfiles-setup-dev-early.service systemd-tmpfiles-clean.service \
        systemd-networkd.service systemd-network-generator.service \
        systemd-resolved.service systemd-udev-load-credentials.service \
        systemd-fsck-root.service 'systemd-fsck@.service' \
        serial-getty@.service getty@.service console-getty.service \
        container-getty@.service 'systemd-imdsd@.service'; do
        install -Dm0644 ${UNPACKDIR}/zz-no-import-credential.conf \
            ${D}${systemd_system_unitdir}/${unit}.d/zz-no-import-credential.conf
    done

    install -m 0644 ${UNPACKDIR}/onekvm-udev.target \
        ${D}${systemd_system_unitdir}/onekvm-udev.target
    install -m 0644 ${UNPACKDIR}/onekvm-udev-coldplug.service \
        ${D}${systemd_system_unitdir}/onekvm-udev-coldplug.service
    sed -i \
        -e 's|@COLDPLUG_AFTER@|${ONEKVM_UDEV_COLDPLUG_AFTER}|g' \
        -e 's|@COLDPLUG_ARGS@|${ONEKVM_UDEV_COLDPLUG_ARGS}|g' \
        -e 's|@SUBSYSTEM_TRIGGER@|${ONEKVM_UDEV_SUBSYSTEM_TRIGGER}|g' \
        ${D}${systemd_system_unitdir}/onekvm-udev-coldplug.service
    install -Dm0644 ${UNPACKDIR}/30-onekvm-udev-coldplug.conf \
        ${D}${systemd_system_unitdir}/onekvm-network-config-prepare.service.d/30-onekvm-udev-coldplug.conf
    for unit in systemd-udevd.service systemd-udevd-control.socket \
        systemd-udevd-kernel.socket systemd-udevd-varlink.socket \
        systemd-udev-trigger.service; do
        install -Dm0644 ${UNPACKDIR}/50-onekvm-udev-part-of.conf \
            ${D}${systemd_system_unitdir}/$unit.d/50-onekvm-udev-part-of.conf
    done
    rm -f \
        ${D}${systemd_system_unitdir}/network-online.target.wants/systemd-networkd-wait-online.service \
        ${D}${systemd_system_unitdir}/sockets.target.wants/systemd-udevd-control.socket \
        ${D}${systemd_system_unitdir}/sockets.target.wants/systemd-udevd-kernel.socket \
        ${D}${systemd_system_unitdir}/sockets.target.wants/systemd-udevd-varlink.socket \
        ${D}${systemd_system_unitdir}/sysinit.target.wants/systemd-udev-trigger.service \
        ${D}${systemd_system_unitdir}/sysinit.target.wants/systemd-udevd.service
}
