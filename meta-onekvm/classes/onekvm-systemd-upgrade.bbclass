# Keep a package's systemd units running while opkg upgrades it.
#
# opkg runs the old package's prerm with "upgrade <version>" before it
# replaces the files. oe-core's systemd_prerm ignores that argument and
# always stops and disables the units, and the stop propagates to every
# unit that Requires= them: upgrading volatile-binds stopped resolved and
# timesyncd, upgrading onekvm-persistence stopped Core. The postinst starts
# only the package's own units again, so those dependents stayed down until
# the next boot.
#
# Skip the stop and disable on upgrade, like Debian's prerm. The postinst
# still reloads systemd, applies enable/preset and, for "enable" packages,
# restarts the units; a restart also restarts the units that require them.
# Removing a package still stops and disables its units.
#
# The body mirrors oe-core's systemd_prerm apart from the "$1" check. The
# distro override wins over the definition that systemd.bbclass adds later.
systemd_prerm:onekvm() {
if [ "$1" != "upgrade" ] && type systemctl >/dev/null 2>/dev/null; then
	if [ -z "$D" ] && systemctl >/dev/null 2>/dev/null; then
		if [ -n "${@systemd_filter_services("${SYSTEMD_SERVICE_ESCAPED}", False, d)}" ]; then
			systemctl stop ${@systemd_filter_services("${SYSTEMD_SERVICE_ESCAPED}", False, d)}
			systemctl disable ${@systemd_filter_services("${SYSTEMD_SERVICE_ESCAPED}", False, d)}
		fi

		# same as above, --global flag is not supported for stop so do disable only
		if [ -n "${@systemd_filter_services("${SYSTEMD_SERVICE_ESCAPED}", True, d)}" ]; then
			systemctl --global disable ${@systemd_filter_services("${SYSTEMD_SERVICE_ESCAPED}", True, d)}
		fi
	fi
fi
}
