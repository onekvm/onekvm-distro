require recipes-kernel/aic8800/aic8800-modules.inc
SUMMARY = "NanoKVM Go AIC8800D80 modules"
COMPATIBLE_MACHINE = "^onekvm-nanokvm-go$"

# These are modular on Go and must be available before mounting the NFS root.
RDEPENDS:${PN} += "kernel-module-cfg80211 kernel-module-bluetooth"
