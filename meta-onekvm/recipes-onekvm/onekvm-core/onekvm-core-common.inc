SUMMARY = "OneKVM server and command-line client"
HOMEPAGE = "https://github.com/onekvm/onekvm-core"
LICENSE = "CLOSED"
LIC_FILES_CHKSUM = ""
PR = "r123"

# Shared by the source recipe in meta-onekvm-private and the prebuilt recipe
# in this layer. Both produce the same packages from the same Core revision.
FILESEXTRAPATHS:prepend := "${THISDIR}/files:"

ONEKVM_EDITION ??= "standard"

# Rust rewrite of cmd/onekvm on refactor/rust-onekvm-server.
# Video/HID stay C ABI plugins; WebRTC is crates.io webrtc 0.12.
ONEKVM_CORE_SRCREV = "6895b2164a6c479924876776d8516db35d3a05cb"

# Prebuilt release archive of this Core revision for one machine and edition.
ONEKVM_CORE_BIN_VERSION = "${PV}-g${@d.getVar('ONEKVM_CORE_SRCREV')[:12]}"
ONEKVM_CORE_BIN_NAME = "onekvm-core-${ONEKVM_CORE_BIN_VERSION}-${MACHINE}-${ONEKVM_EDITION}"

SRC_URI = "\
	file://20-onekvm.network \
	file://onekvm.service \
	file://onekvm.socket \
	file://onekvm-hostapd.service \
	file://onekvm-wifi-provision.service \
	file://30-wifi-provision.conf \
	file://onekvm-xl2tpd.service \
	file://50-onekvm-ppp-restart.conf \
	file://onekvm-firewall.service \
	file://onekvm-firewall-trial.service \
	file://onekvm-update-fetch.service \
	file://onekvm-mtp.service \
	file://onekvm-msd-helper.socket \
	file://onekvm-msd-helper@.service \
	file://onekvm.conf \
	file://onekvm-pre.target \
	file://onekvm.target \
	file://onekvm-ready.target \
	file://onekvm-network-config-prepare.service \
	file://onekvm-usb-network-modules.service \
	file://onekvm-usb-network-hotplug.service \
	file://onekvm-virtual-network-hotplug.service \
	file://onekvm-firstboot.service \
	file://onekvm-network-policy.service \
	file://20-onekvm-network-policy.conf \
	file://20-onekvm-ntp-policy.conf \
	file://50-onekvm-firewall-needed.conf \
	file://98-onekvm-cli.preset \
	file://onekvm-reboot.timer \
	file://dropbear.socket.d/onekvm.conf \
	file://org.onekvm.Core1.conf \
	file://org.onekvm.Screen.conf \
"

inherit systemd

PACKAGECONFIG ??= ""
PACKAGECONFIG[crypto-diag] = ",,,"

# The pinned preview still links FDK-AAC. New Core builds leave AAC to RDP.
ONEKVM_CORE_LEGACY_AAC = "${@'1' if d.getVar('ONEKVM_CORE_SRCREV') == '6895b2164a6c479924876776d8516db35d3a05cb' and not d.getVar('EXTERNALSRC') else '0'}"
ONEKVM_CORE_LEGACY_AAC_DEP = "${@' fdk-aac' if d.getVar('ONEKVM_CORE_LEGACY_AAC') == '1' else ''}"

# The prebuilt executables need these libraries' shlib data too.
DEPENDS += "alsa-lib libopus openssl lz4${ONEKVM_CORE_LEGACY_AAC_DEP}"
RDEPENDS:${PN} += "alsa-lib libopus openssl lz4${ONEKVM_CORE_LEGACY_AAC_DEP}"

# $1: directory holding Core's executables.
onekvm_core_install_binaries() {
	install -Dm0755 $1/onekvm-server ${D}${bindir}/onekvm-server
	install -Dm0755 $1/onekvm-cli ${D}${bindir}/onekvm-cli
	install -Dm0755 $1/onekvm-no-signal-cache ${D}${bindir}/onekvm-no-signal-cache
	install -Dm0755 $1/onekvm-msd-helper \
		${D}${libexecdir}/onekvm/onekvm-msd-helper
	if [ -x "$1/onekvm-wifi-provision" ]; then
		install -Dm0755 "$1/onekvm-wifi-provision" \
			${D}${libexecdir}/onekvm/onekvm-wifi-provision
	fi
	# The checker survives application switches, including a downgrade of CLI.
	# Prebuilt archives predating the checker contain no matching executable.
	if [ -x "$1/check-deployment-config" ]; then
		install -Dm0755 "$1/check-deployment-config" \
			${D}${libexecdir}/onekvm/check-deployment-config
	fi
	if [ "${@bb.utils.contains('PACKAGECONFIG', 'crypto-diag', '1', '0', d)}" = 1 ]; then
		install -Dm0755 $1/onekvm-crypto-bench \
			${D}${libexecdir}/onekvm/onekvm-crypto-bench
		install -Dm0755 $1/onekvm-crypto-ipc-check \
			${D}${libexecdir}/onekvm/onekvm-crypto-ipc-check
	fi
	ln -sf onekvm-cli ${D}${bindir}/cli
}

# Everything else Core ships. Each recipe defines onekvm_core_has <feature>,
# which succeeds when its Core build supports that feature.
onekvm_core_install_files() {
	install -d -m 0755 ${D}${sysconfdir}/onekvm
	install -d -m 0755 ${D}${sysconfdir}/systemd/system/dropbear.socket.d
	install -d -m 0755 ${D}${sysconfdir}/systemd/timesyncd.conf.d
	install -d -m 0700 ${D}/root/.ssh
	install -Dm0644 ${UNPACKDIR}/onekvm.service \
		${D}${systemd_system_unitdir}/onekvm.service
	# Pulled in by onekvm.service; not enabled on its own.
	install -Dm0644 ${UNPACKDIR}/onekvm.socket \
		${D}${systemd_system_unitdir}/onekvm.socket
	# Started and stopped by Core for the hotspot; not enabled at boot.
	install -Dm0644 ${UNPACKDIR}/onekvm-hostapd.service \
		${D}${systemd_system_unitdir}/onekvm-hostapd.service
	# Core revisions with built-in onboarding have no separate provisioner.
	if [ -x ${D}${libexecdir}/onekvm/onekvm-wifi-provision ]; then
		install -Dm0644 ${UNPACKDIR}/onekvm-wifi-provision.service \
			${D}${systemd_system_unitdir}/onekvm-wifi-provision.service
		install -Dm0644 ${UNPACKDIR}/30-wifi-provision.conf \
			${D}${systemd_system_unitdir}/onekvm.service.d/30-wifi-provision.conf
	fi
	# Enabled and disabled by Core while L2TP clients are configured.
	install -Dm0644 ${UNPACKDIR}/onekvm-xl2tpd.service \
		${D}${systemd_system_unitdir}/onekvm-xl2tpd.service
	# Retries the ppp package's unit, which Core runs for PPPoE and PPTP.
	install -Dm0644 ${UNPACKDIR}/50-onekvm-ppp-restart.conf \
		${D}${systemd_system_unitdir}/ppp@.service.d/50-onekvm-restart.conf
	# Core runs no nft: one unit installs the confirmed firewall policy
	# at boot, the other holds a change until Core confirms it.
	install -Dm0644 ${UNPACKDIR}/onekvm-firewall.service \
		${D}${systemd_system_unitdir}/onekvm-firewall.service
	install -Dm0644 ${UNPACKDIR}/onekvm-firewall-trial.service \
		${D}${systemd_system_unitdir}/onekvm-firewall-trial.service
	# Started by Core for a system update download; not enabled at boot.
	install -Dm0644 ${UNPACKDIR}/onekvm-update-fetch.service \
		${D}${systemd_system_unitdir}/onekvm-update-fetch.service
	# Started and stopped by Core for USB MTP; not enabled at boot.
	install -Dm0644 ${UNPACKDIR}/onekvm-mtp.service \
		${D}${systemd_system_unitdir}/onekvm-mtp.service
	# Formats and mounts drive images and runs the browser ISO NBD device
	# for Core, one instance per request.
	install -Dm0644 ${UNPACKDIR}/onekvm-msd-helper.socket \
		${D}${systemd_system_unitdir}/onekvm-msd-helper.socket
	install -Dm0644 ${UNPACKDIR}/onekvm-msd-helper@.service \
		${D}${systemd_system_unitdir}/onekvm-msd-helper@.service
	install -Dm0644 ${UNPACKDIR}/onekvm.conf \
		${D}${nonarch_libdir}/tmpfiles.d/onekvm.conf
	install -Dm0644 ${UNPACKDIR}/onekvm-pre.target \
		${D}${systemd_system_unitdir}/onekvm-pre.target
	install -Dm0644 ${UNPACKDIR}/onekvm.target \
		${D}${systemd_system_unitdir}/onekvm.target
	install -Dm0644 ${UNPACKDIR}/onekvm-ready.target \
		${D}${systemd_system_unitdir}/onekvm-ready.target
	install -Dm0644 ${UNPACKDIR}/onekvm-network-config-prepare.service \
		${D}${systemd_system_unitdir}/onekvm-network-config-prepare.service
	install -Dm0644 ${UNPACKDIR}/onekvm-usb-network-modules.service \
		${D}${systemd_system_unitdir}/onekvm-usb-network-modules.service
	install -Dm0644 ${UNPACKDIR}/onekvm-usb-network-hotplug.service \
		${D}${systemd_system_unitdir}/onekvm-usb-network-hotplug.service
	# Core holds this while networkd owns VLANs, tunnels or WireGuard links.
	install -Dm0644 ${UNPACKDIR}/onekvm-virtual-network-hotplug.service \
		${D}${systemd_system_unitdir}/onekvm-virtual-network-hotplug.service
	install -Dm0644 ${UNPACKDIR}/onekvm-firstboot.service \
		${D}${systemd_system_unitdir}/onekvm-firstboot.service
	install -Dm0644 ${UNPACKDIR}/onekvm-network-policy.service \
		${D}${systemd_system_unitdir}/onekvm-network-policy.service
	# The capability marker is installed only for policy-aware Core builds.
	if onekvm_core_has network-policy-v1; then
		install -d ${D}${datadir}/onekvm
		printf '1\n' >${D}${datadir}/onekvm/network-policy-v1
	fi
	for unit in systemd-networkd.service systemd-resolved.service onekvm.service; do
		install -Dm0644 ${UNPACKDIR}/20-onekvm-network-policy.conf \
			${D}${systemd_system_unitdir}/$unit.d/20-onekvm-network-policy.conf
	done
	install -Dm0644 ${UNPACKDIR}/20-onekvm-ntp-policy.conf \
		${D}${systemd_system_unitdir}/systemd-timesyncd.service.d/20-onekvm-network-policy.conf
	# Only a CLI that answers --needed may decide to skip the firewall units;
	# an older one would reject the option and skip them while a policy is on.
	if onekvm_core_has firewall-needed; then
		for unit in onekvm-firewall-modules.service onekvm-firewall.service; do
			install -Dm0644 ${UNPACKDIR}/50-onekvm-firewall-needed.conf \
				${D}${systemd_system_unitdir}/$unit.d/50-onekvm-firewall-needed.conf
		done
	fi
	install -Dm0644 ${UNPACKDIR}/98-onekvm-cli.preset \
		${D}${systemd_unitdir}/system-preset/98-onekvm-cli.preset
	install -Dm0644 ${UNPACKDIR}/onekvm-reboot.timer \
		${D}${systemd_system_unitdir}/onekvm-reboot.timer
	install -Dm0644 ${UNPACKDIR}/dropbear.socket.d/onekvm.conf \
		${D}${sysconfdir}/systemd/system/dropbear.socket.d/onekvm.conf
	install -Dm0644 ${UNPACKDIR}/20-onekvm.network \
		${D}${systemd_unitdir}/network/20-onekvm.network
	install -Dm0644 ${UNPACKDIR}/org.onekvm.Core1.conf \
		${D}${datadir}/dbus-1/system.d/org.onekvm.Core1.conf
	install -Dm0644 ${UNPACKDIR}/org.onekvm.Screen.conf \
		${D}${datadir}/dbus-1/system.d/org.onekvm.Screen.conf
}

pkg_postinst:${PN}:append () {
	if [ -z "$D" ] && command -v systemd-tmpfiles >/dev/null 2>&1; then
		systemd-tmpfiles --create ${nonarch_libdir}/tmpfiles.d/onekvm.conf >/dev/null 2>&1 || true
	fi
}

SYSTEMD_PACKAGES = "${PN} onekvm-cli"
SYSTEMD_SERVICE:${PN} = "onekvm.service onekvm-ready.target onekvm-usb-network-modules.service onekvm-firewall.service onekvm-msd-helper.socket"
SYSTEMD_SERVICE:onekvm-cli = "onekvm-network-config-prepare.service onekvm-firstboot.service onekvm-network-policy.service"
SYSTEMD_AUTO_ENABLE:${PN} = "enable"
SYSTEMD_AUTO_ENABLE:onekvm-cli = "preset"

PACKAGES =+ "onekvm-cli onekvm-crypto-diag onekvm-config-compat"

FILES:onekvm-config-compat = "${libexecdir}/onekvm/check-deployment-config"
FILES:onekvm-crypto-diag = "${libexecdir}/onekvm/onekvm-crypto-bench ${libexecdir}/onekvm/onekvm-crypto-ipc-check"
FILES:onekvm-cli = "${bindir}/onekvm-cli ${bindir}/cli ${systemd_system_unitdir}/onekvm-network-config-prepare.service ${systemd_system_unitdir}/onekvm-firstboot.service ${systemd_unitdir}/system-preset/98-onekvm-cli.preset"
FILES:onekvm-cli += "${systemd_system_unitdir}/onekvm-firewall-modules.service.d/50-onekvm-firewall-needed.conf ${systemd_system_unitdir}/onekvm-firewall.service.d/50-onekvm-firewall-needed.conf"
FILES:onekvm-cli += "${systemd_system_unitdir}/onekvm-network-policy.service ${systemd_system_unitdir}/systemd-networkd.service.d/20-onekvm-network-policy.conf ${systemd_system_unitdir}/systemd-resolved.service.d/20-onekvm-network-policy.conf ${systemd_system_unitdir}/systemd-timesyncd.service.d/20-onekvm-network-policy.conf ${datadir}/onekvm/network-policy-v1"
FILES:${PN} += "${systemd_system_unitdir}/onekvm.service.d/20-onekvm-network-policy.conf"
FILES:${PN} += "${systemd_system_unitdir}/onekvm-hostapd.service ${systemd_system_unitdir}/onekvm-xl2tpd.service"
FILES:${PN} += "${libexecdir}/onekvm/onekvm-wifi-provision ${systemd_system_unitdir}/onekvm-wifi-provision.service ${systemd_system_unitdir}/onekvm.service.d/30-wifi-provision.conf"
FILES:${PN} += "${systemd_system_unitdir}/ppp@.service.d/50-onekvm-restart.conf"
FILES:${PN} += "${systemd_system_unitdir}/onekvm-firewall.service ${systemd_system_unitdir}/onekvm-firewall-trial.service"
FILES:${PN} += "${systemd_system_unitdir}/onekvm-update-fetch.service"
FILES:${PN} += "${systemd_system_unitdir}/onekvm.socket"
FILES:${PN} += "${systemd_system_unitdir}/onekvm-mtp.service"
FILES:${PN} += "${libexecdir}/onekvm/onekvm-msd-helper ${systemd_system_unitdir}/onekvm-msd-helper.socket ${systemd_system_unitdir}/onekvm-msd-helper@.service"
FILES:${PN} += "${systemd_unitdir}/network/20-onekvm.network ${systemd_system_unitdir}/onekvm-pre.target ${systemd_system_unitdir}/onekvm.target ${systemd_system_unitdir}/onekvm-ready.target ${systemd_system_unitdir}/onekvm-reboot.timer ${nonarch_libdir}/tmpfiles.d/onekvm.conf ${sysconfdir}/systemd/system/dropbear.socket.d/onekvm.conf ${datadir}/dbus-1/system.d/org.onekvm.Core1.conf ${datadir}/dbus-1/system.d/org.onekvm.Screen.conf /root/.ssh"

RDEPENDS:${PN} += " \
    onekvm-cli (= ${EXTENDPKGV}) \
    onekvm-kernel-module-netfilter \
    ca-certificates \
    dbus \
    systemd-networkd \
    systemd-extra-utils \
    exfatprogs \
    onekvm-kernel-module-nbd \
    umtprd \
"
FILES:${PN} += "${systemd_system_unitdir}/onekvm-usb-network-modules.service ${systemd_system_unitdir}/onekvm-usb-network-hotplug.service ${systemd_system_unitdir}/onekvm-virtual-network-hotplug.service"
RDEPENDS:onekvm-cli += "dbus nftables"
INSANE_SKIP:${PN} += "already-stripped"
INSANE_SKIP:onekvm-cli += "already-stripped"
