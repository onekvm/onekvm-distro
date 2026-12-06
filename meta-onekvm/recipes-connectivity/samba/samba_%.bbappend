# OneKVM runs smbd through the extension-owned configuration and unit. Keep
# the upstream Samba units dormant so they cannot claim TCP 445 first.
SYSTEMD_AUTO_ENABLE:samba-base = "disable"

# The integrated server is standalone and uses tdbsam. Printing, LDAP/AD,
# Kerberos and mDNS support add a large dependency closure but are unused.
PACKAGECONFIG:remove = "cups ldap zeroconf"
RDEPENDS:samba:remove = "samba-python3 samba-dsdb-modules python3"
EXTRA_OECONF:append = " --disable-iprint --without-ads --with-shared-modules=!vfs_snapper"
