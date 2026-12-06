# Bluetooth is powered explicitly by Core only during first-run provisioning.
# Do not briefly enable it on every boot before Core reads the saved setup state.
do_install:append:ax620e() {
    sed -i '/^\[Policy\]/a AutoEnable=false' ${D}${sysconfdir}/bluetooth/main.conf
}
