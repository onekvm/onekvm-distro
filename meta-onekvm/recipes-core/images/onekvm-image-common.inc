require onekvm-image-security.inc

IMAGE_INSTALL = "packagegroup-core-boot packagegroup-onekvm systemd-analyze ${CORE_IMAGE_EXTRA_INSTALL}"
IMAGE_LINGUAS = "en-us"

IMAGE_FEATURES += "package-management ssh-server-dropbear"

# The extension host creates dedicated service accounts at runtime.
ROOTFS_RO_UNNEEDED:remove = "shadow base-passwd"
ROOTFS_POSTUNINSTALL_COMMAND += "onekvm_assert_extension_account_tools"

onekvm_assert_extension_account_tools() {
    for tool in groupadd useradd; do
        [ -x "${IMAGE_ROOTFS}${sbindir}/$tool" ] || \
            bbfatal "OneKVM image is missing ${sbindir}/$tool required by the extension host"
    done
}

# OneKVM performs its own application and slot identity checks before marking
# a boot successful. The generic RAUC unit would mark the slot too early.
BAD_RECOMMENDATIONS += "rauc-mark-good"

inherit core-image
inherit onekvm-root-verity

IMAGE_PREPROCESS_COMMAND += "onekvm_prepare_opkg_baseline; "
do_rootfs[vardeps] += "ONEKVM_BUILD_ID"

onekvm_prepare_opkg_baseline() {
    opkg_db="${IMAGE_ROOTFS}${localstatedir}/lib/opkg"
    baseline="${IMAGE_ROOTFS}${datadir}/onekvm/opkg-baseline"
    if [ -L "$opkg_db" ]; then
        [ "$(readlink "$opkg_db")" = /run/onekvm/opkg ] || \
            bbfatal "Unexpected runtime opkg database link: $opkg_db"
    elif [ -d "$opkg_db" ]; then
        [ -s "$opkg_db/status" ] || bbfatal "Missing image opkg status: $opkg_db"
        rm -rf "$baseline"
        install -d "$baseline"
        cp -a "$opkg_db/." "$baseline/"
    fi
    # do_image can rerun with the same rootfs after the package database has
    # been relocated. Keep the baseline that matches that rootfs in this case.
    [ -s "$baseline/status" ] || bbfatal "Missing image opkg baseline: $baseline"
    onekvm_assert_opkg_baseline "$baseline/status"
    printf '%s\n' "${ONEKVM_BUILD_ID}" \
        >${IMAGE_ROOTFS}${datadir}/onekvm/build-id
    printf '%s\n' "${ONEKVM_BUILD_ID}" \
        >${IMAGE_ROOTFS}${sysconfdir}/onekvm-build-id
    if [ -f ${IMAGE_ROOTFS}${sysconfdir}/os-release ]; then
        if grep -q '^BUILD_ID=' ${IMAGE_ROOTFS}${sysconfdir}/os-release; then
            sed -i "s#^BUILD_ID=.*#BUILD_ID=\"${ONEKVM_BUILD_ID}\"#" \
                ${IMAGE_ROOTFS}${sysconfdir}/os-release
        else
            printf 'BUILD_ID="%s"\n' "${ONEKVM_BUILD_ID}" \
                >>${IMAGE_ROOTFS}${sysconfdir}/os-release
        fi
    fi

    module_root=${IMAGE_ROOTFS}${nonarch_base_libdir}/modules
    if [ -d "$module_root" ]; then
        module_found=
        for module_dir in "$module_root"/*; do
            [ -d "$module_dir" ] || continue
            [ -z "$module_found" ] || bbfatal "Image must identify exactly one kernel build"
            module_found=1
            printf '%s\n' "${ONEKVM_BUILD_ID}" >"$module_dir/onekvm-build-id"
            [ -s "$module_dir/onekvm-kernel.json" ] && \
            [ -s "$module_dir/onekvm-kernel-magic" ] || \
                bbfatal "Image kernel is missing its build identity: $module_dir"
            install -m0644 "$module_dir/onekvm-kernel.json" \
                ${IMAGE_ROOTFS}${datadir}/onekvm/kernel.json
            install -m0644 "$module_dir/onekvm-kernel-magic" \
                ${IMAGE_ROOTFS}${datadir}/onekvm/kernel-magic
        done
        [ "$module_found" = 1 ] || bbfatal "Image must identify exactly one kernel build"
    fi
    if [ ! -L "$opkg_db" ]; then
        rm -rf "$opkg_db"
        ln -s /run/onekvm/opkg "$opkg_db"
    fi
    sed -i \
        's#^option lists_dir.*#option lists_dir /data/pkg-state/opkg/lists#' \
        ${IMAGE_ROOTFS}${sysconfdir}/opkg/opkg.conf
}

onekvm_assert_opkg_baseline() {
    unconfigured=$(awk '
        /^Package:/ { package = $2 }
        /^Status:/ && $NF != "installed" { print package ": " $0 }
    ' "$1") || bbfatal "Cannot read image package status: $1"
    [ -z "$unconfigured" ] || bbfatal "Unconfigured image packages:\n$unconfigured"
}

IMAGE_ROOTFS_SIZE = "262144"
IMAGE_ROOTFS_EXTRA_SPACE = "65536"
