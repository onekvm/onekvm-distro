# musl's utmp APIs are stubs. Use the same utmps records as the SSH server
# for who, users and pinky, including the matching structure and paths.
inherit utmps-client

# This selects the session provider for who, not the init system. Dropbear
# records in utmps; logind is not used to register these sessions.
EXTRA_OECONF:append:libc-musl = " --disable-systemd"
