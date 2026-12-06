# Wget already uses libidn2 and libunistring. Reuse them for Unicode PSL
# checks instead of bringing the full ICU data set into the appliance.
PACKAGECONFIG:remove = "icu"
PACKAGECONFIG:append = " idn2"
