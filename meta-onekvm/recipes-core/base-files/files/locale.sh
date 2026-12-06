# Default UTF-8 locale for login shells (BusyBox ash, bash, ...).
# Dropbear copies LANG from its own environment; /etc/locale.conf is the
# systemd system default. Override C/POSIX so SSH and serial consoles match.
if [ -z "${LANG-}" ] || [ "$LANG" = "C" ] || [ "$LANG" = "POSIX" ]; then
	if [ -r /etc/locale.conf ]; then
		. /etc/locale.conf
	fi
	LANG=${LANG:-en_US.UTF-8}
fi
export LANG

if [ -z "${MUSL_LOCPATH-}" ] && [ -d /usr/share/i18n/locales/musl ]; then
	MUSL_LOCPATH=/usr/share/i18n/locales/musl
	export MUSL_LOCPATH
fi
