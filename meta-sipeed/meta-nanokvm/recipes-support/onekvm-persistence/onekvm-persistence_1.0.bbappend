SRCREV_lifecycle:onekvm-nanokvm = "afffb787a4019471329805cdde0e810b433c57df"
SRCREV_machine:onekvm-nanokvm = "e7592e93e6bab1abfc5f04bd6f58480c6fa8bba6"
SRCREV_FORMAT:onekvm-nanokvm = "lifecycle_machine"

SRC_URI:onekvm-nanokvm = " \
    git://github.com/onekvm/onekvm-system-lifecycle.git;protocol=https;branch=main;name=lifecycle \
    git://github.com/onekvm/onekvm-nanokvm-sg200x-machine.git;protocol=https;branch=main;name=machine;destsuffix=machine \
"

# externalsrc replaces lifecycle's fetch/unpack tasks. The auxiliary machine
# repository must remain available for this one storage unit during debug builds.
ONEKVM_PERSISTENCE_STORAGE_UNIT = "${UNPACKDIR}/machine/storage/onekvm-device-nanokvm-storage.service"
python __anonymous() {
    import os
    if d.getVar("EXTERNALSRC") and d.getVar("MACHINE") == "onekvm-nanokvm":
        for repo in ("onekvm-nanokvm-sg200x-machine", "onekvm-nanokvm-machine"):
            candidate = "/sources/%s/storage/onekvm-device-nanokvm-storage.service" % repo
            if os.path.exists(candidate):
                path = candidate
                break
        else:
            path = "/sources/onekvm-nanokvm-sg200x-machine/storage/onekvm-device-nanokvm-storage.service"
        d.setVar("ONEKVM_PERSISTENCE_STORAGE_UNIT", path)
        d.appendVarFlag("do_install", "file-checksums", " %s:True" % path)
}

do_install:append:onekvm-nanokvm() {
    install -Dm0644 ${ONEKVM_PERSISTENCE_STORAGE_UNIT} \
        ${D}${systemd_system_unitdir}/onekvm-device-nanokvm-storage.service
    install -d ${D}${systemd_system_unitdir}/sysinit.target.wants
    ln -snf ../onekvm-device-nanokvm-storage.service \
        ${D}${systemd_system_unitdir}/sysinit.target.wants/onekvm-device-nanokvm-storage.service
}

FILES:${PN}:append:onekvm-nanokvm = " \
    ${systemd_system_unitdir}/onekvm-device-nanokvm-storage.service \
    ${systemd_system_unitdir}/sysinit.target.wants/onekvm-device-nanokvm-storage.service \
"

# NanoKVM deployments: onekvm-deploy and its recovery service.
RDEPENDS:${PN}:append:onekvm-nanokvm = " curl python3-compression python3-crypt python3-io python3-json"

do_install:append:onekvm-nanokvm() {
    install -Dm0755 ${S}/deployment/onekvm-deploy ${D}${bindir}/onekvm-deploy
    install -Dm0644 ${S}/deployment/deploy_manifest.py ${D}${libexecdir}/onekvm/deployment/deploy_manifest.py
    install -Dm0644 ${S}/deployment/onekvm-deployment-recover.service \
        ${D}${systemd_system_unitdir}/onekvm-deployment-recover.service
    install -Dm0644 ${S}/deployment/20-deployment.conf \
        ${D}${systemd_system_unitdir}/onekvm.service.d/20-deployment.conf
}

FILES:${PN}:append:onekvm-nanokvm = " ${systemd_system_unitdir}/onekvm-deployment-recover.service \
    ${systemd_system_unitdir}/onekvm.service.d/20-deployment.conf"
