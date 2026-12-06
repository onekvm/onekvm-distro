SUMMARY = "Prebuilt Node.js for JavaScript build tools"
DESCRIPTION = "The official Node.js release for the build host. Recipes that \
only run JavaScript build tools such as pnpm and Vite depend on this instead \
of nodejs-native, which compiles V8 for one to three hours whenever its \
signature changes."
HOMEPAGE = "https://nodejs.org/"
LICENSE = "MIT & ISC & BSD-2-Clause & BSD-3-Clause & Artistic-2.0 & Apache-2.0 & BlueOak-1.0.0"
LIC_FILES_CHKSUM = "file://LICENSE;md5=b195f4ea4368177a2fd84b879f09cba8"

inherit native

NODEJS_BIN_ARCH = "${@{'x86_64': 'x64', 'aarch64': 'arm64'}.get(d.getVar('BUILD_ARCH'), 'unsupported')}"
SRC_URI = "https://nodejs.org/dist/v${PV}/node-v${PV}-linux-${NODEJS_BIN_ARCH}.tar.xz;name=${NODEJS_BIN_ARCH}"
SRC_URI[x64.sha256sum] = "d60acfe00a2932254bb0ad20e01b0d74397a0875595de719654b214f4b03f307"
SRC_URI[arm64.sha256sum] = "fff4078c5def658577f92c88db7db3bc0072924bfb93fe52c1e744a54e94abb8"
S = "${UNPACKDIR}/node-v${PV}-linux-${NODEJS_BIN_ARCH}"

python () {
    if d.getVar('NODEJS_BIN_ARCH') == 'unsupported':
        raise bb.parse.SkipRecipe('no prebuilt Node.js for build architecture %s' % d.getVar('BUILD_ARCH'))
}

do_configure[noexec] = "1"
do_compile[noexec] = "1"

# bin/ holds node and the corepack, npm and npx links into lib/node_modules.
do_install() {
    install -d ${D}${prefix}
    cp -R --no-preserve=ownership ${S}/bin ${S}/lib ${D}${prefix}/
}
