SUMMARY = "NanoKVM Pro SD Trusted Firmware-A"
DESCRIPTION = "AX620E/AX630C BL31 for the isolated SD boot chain, without OP-TEE or eMMC firmware updates"
LICENSE = "BSD-3-Clause"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/BSD-3-Clause;md5=550794465ba0ec5312d6919e203a55f9"
COMPATIBLE_MACHINE = "^onekvm-nanokvm-pro$"
SRC_URI = "git://github.com/onekvm/ax620e_sdk.git;protocol=https;branch=main;subpath=boot/atf/arm-trusted-firmware-2.7;destsuffix=atf"
SRCREV = "f10976cea9f41c607954168405169425a189276c"
S = "${UNPACKDIR}/atf"
require recipes-bsp/atf/onekvm-ax620e-atf.inc

ONEKVM_ATF_DEPLOY_SUBDIR = "ax620e-atf"

python do_deploy:append() {
    import hashlib, json
    with open(binary, 'rb') as stream:
        payload = stream.read()
    with open(os.path.join(out, 'manifest.json'), 'w') as stream:
        json.dump({'source_revision': d.getVar('SRCREV'), 'scope': 'OneKVM SD only',
                   'optee': False, 'load_address': '0x40040000', 'size': len(payload),
                   'sha256': hashlib.sha256(payload).hexdigest()}, stream, indent=2)
        stream.write('\n')
}
