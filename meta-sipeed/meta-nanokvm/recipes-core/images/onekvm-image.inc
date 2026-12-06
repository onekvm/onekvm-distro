# Keep GLib for RAUC, without its recommended desktop MIME database and
# the otherwise unused libxml2 dependency.
BAD_RECOMMENDATIONS:append:onekvm-nanokvm = " shared-mime-info"

ROOTFS_POSTPROCESS_COMMAND:append:onekvm-nanokvm = " onekvm_regenerate_module_metadata; onekvm_disable_virtual_getty; onekvm_assert_ssh_defaults; onekvm_assert_crypto_offload;"

onekvm_regenerate_module_metadata() {
    module_root=${IMAGE_ROOTFS}${nonarch_base_libdir}/modules
    for module_dir in "$module_root"/*; do
        [ -d "$module_dir" ] || continue
        kernel_version=${module_dir##*/}
        depmodwrapper -a -b ${IMAGE_ROOTFS} "$kernel_version"
    done
}

onekvm_disable_virtual_getty() {
    rm -f \
        ${IMAGE_ROOTFS}${sysconfdir}/systemd/system/getty.target.wants/getty@tty1.service
}

onekvm_assert_ssh_defaults() {
    ssh_socket=${IMAGE_ROOTFS}${sysconfdir}/systemd/system/sockets.target.wants/dropbear.socket
    if [ -e "$ssh_socket" ] || [ -L "$ssh_socket" ]; then
        bbfatal "NanoKVM image unexpectedly enables dropbear.socket"
    fi

    if [ -e "${IMAGE_ROOTFS}/root/.ssh/authorized_keys" ]; then
        bbfatal "NanoKVM image unexpectedly contains pre-authorized SSH keys"
    fi

    dropbear_defaults=${IMAGE_ROOTFS}${sysconfdir}/default/dropbear
    if ! grep -Eq '^DROPBEAR_EXTRA_ARGS="([^"]*[[:space:]])?-s([[:space:]][^"]*)?"$' "$dropbear_defaults"; then
        bbfatal "NanoKVM image must disable Dropbear password authentication"
    fi
    if grep -Eq '^DROPBEAR_EXTRA_ARGS="([^"]*[[:space:]])?-B([[:space:]][^"]*)?"$' "$dropbear_defaults"; then
        bbfatal "NanoKVM image unexpectedly allows blank SSH passwords"
    fi
}

onekvm_assert_crypto_offload() {
    module_root=${IMAGE_ROOTFS}${nonarch_base_libdir}/modules
    for module_name in \
        extra/onekvm/onekvm_crypto_offload.ko \
        extra/onekvm/onekvm_sg2002_ghash_opt.ko \
        kernel/drivers/crypto/cvitek-spacc.ko; do
        found=0
        for module_dir in "$module_root"/*; do
            [ -d "$module_dir" ] || continue
            if [ -f "$module_dir/$module_name" ]; then
                found=1
                break
            fi
        done
        if [ "$found" -ne 1 ]; then
            bbfatal "NanoKVM image is missing required crypto offload module: $module_name"
        fi
    done

    modules_load=${IMAGE_ROOTFS}${nonarch_libdir}/modules-load.d/onekvm-device-nanokvm-cryptodma.conf
    if [ ! -f "$modules_load" ]; then
        bbfatal "NanoKVM image is missing the crypto offload modules-load configuration"
    fi
}
