# Drop-ins of the single-core boot ordering shared by the board boot-tuning
# recipes: the discovery service, the extension host and the extensions
# slice use only idle CPU time during boot, and the D-Bus socket comes up
# early. Each recipe installs them under its own drop-in names.
FILESEXTRAPATHS:prepend := "${THISDIR}/files:"
