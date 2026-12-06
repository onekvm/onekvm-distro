# meta-oe still sets COMPATIBLE_HOST:riscv64 = "null". Allow lab IPKs for
# NanoKVM; this does not add Node.js to the default image.
COMPATIBLE_HOST:riscv64 = "${HOST_SYS}"

# -g inflates target V8 objects to ~8G and OOMs gcc-ar/ld; lab IPK is stripped.
DEBUG_FLAGS:remove = "-g"

# Debug split keeps TMPDIR strings in DWARF; lab does not install -dbg.
INSANE_SKIP:${PN}-dbg += "buildpaths"
INSANE_SKIP:${PN}-src += "buildpaths"

# Use distro PARALLEL_MAKE (-j8 = nproc). ar/link stay serialized below.

# Debug objects make GNU ld huge; drop keep-memory. Lab IPK does not need ptest/cctest.
LDFLAGS:append = " -Wl,--no-keep-memory"
PTEST_ENABLED = "0"

# Target libv8_base_without_compiler.a indexes ~8G of -g objects. Parallel
# gcc-ar / ld at -j4 gets SIGKILL; serialize ar and link only.
do_compile:prepend() {
    cat > "${WORKDIR}/ar.target" << EOF
#!/bin/sh
exec flock "${WORKDIR}/ar.lock" ${AR} "\$@"
EOF
    cat > "${WORKDIR}/ar.host" << EOF
#!/bin/sh
exec flock "${WORKDIR}/ar.lock" ar "\$@"
EOF
    cat > "${WORKDIR}/link.target" << EOF
#!/bin/sh
exec flock "${WORKDIR}/link.lock" ${CXX} "\$@"
EOF
    cat > "${WORKDIR}/link.host" << EOF
#!/bin/sh
exec flock "${WORKDIR}/link.lock" ${BUILD_CXX} "\$@"
EOF
    chmod +x "${WORKDIR}/ar.target" "${WORKDIR}/ar.host" "${WORKDIR}/link.target" "${WORKDIR}/link.host"
}

EXTRA_OEMAKE += "AR.target=${WORKDIR}/ar.target AR.host=${WORKDIR}/ar.host"
EXTRA_OEMAKE += "LINK.target=${WORKDIR}/link.target LINK.host=${WORKDIR}/link.host"

# Default `all` also links cctest + node_mksnapshot; those three lds (~4G each) OOM.
do_compile() {
    install -D ${RECIPE_SYSROOT_NATIVE}/etc/ssl/openssl.cnf ${B}/deps/openssl/nodejs-openssl.cnf
    install -D ${B}/v8-qemu-wrapper.sh ${B}/out/Release/v8-qemu-wrapper.sh
    oe_runmake BUILDTYPE=Release node
}
