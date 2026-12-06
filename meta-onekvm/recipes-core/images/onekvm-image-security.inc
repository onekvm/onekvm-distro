# Shared authentication policy for every OneKVM root filesystem.
#
# The build defaults must never create an empty root password or an implicit
# serial root shell. A system password can be set later from an authenticated
# recovery or Web terminal session when local root access is required.
IMAGE_FEATURES:remove = "empty-root-password allow-empty-password allow-root-login serial-autologin-root"

# The upstream hook would advertise an unauthenticated root console when an
# empty password slips through. Remove it and fail the image build instead.
ROOTFS_POSTPROCESS_COMMAND:remove = "add_empty_root_password_note"
ROOTFS_POSTPROCESS_COMMAND:append = " onekvm_assert_authentication_defaults;"

onekvm_assert_authentication_defaults() {
    shadow_file=${IMAGE_ROOTFS}${sysconfdir}/shadow
    if [ ! -r "$shadow_file" ]; then
        bbfatal "OneKVM image is missing /etc/shadow"
    fi

    root_password=$(sed -n 's/^root:\([^:]*\):.*/\1/p' "$shadow_file")
    if [ -z "$root_password" ]; then
        bbfatal "OneKVM image contains an empty root password"
    fi

    if grep -Rqs -- '--autologin[[:space:]]\+root' \
        "${IMAGE_ROOTFS}${systemd_system_unitdir}" \
        "${IMAGE_ROOTFS}${base_bindir}" \
        "${IMAGE_ROOTFS}${sysconfdir}/inittab" 2>/dev/null; then
        bbfatal "OneKVM image enables root serial auto-login"
    fi

    if [ -e "${IMAGE_ROOTFS}${sysconfdir}/issue" ] &&
       grep -Fq "no password will be asked" "${IMAGE_ROOTFS}${sysconfdir}/issue"; then
        bbfatal "OneKVM image contains the empty-password login banner"
    fi
}
