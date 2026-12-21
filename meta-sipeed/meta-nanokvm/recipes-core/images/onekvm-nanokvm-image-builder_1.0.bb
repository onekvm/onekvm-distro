SUMMARY = "OneKVM NanoKVM SD card image"
DESCRIPTION = "SD card image that expands to the production A/B layout on first boot"
LICENSE = "GPL-3.0-only"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/GPL-3.0-only;md5=c79ff39f19dfec6d293b95dea7b07891"

inherit deploy

DEPENDS = "dosfstools-native mtools-native squashfs-tools-native util-linux-native"

COMPATIBLE_MACHINE = "^onekvm-nanokvm$"

do_deploy[depends] += " onekvm-storage-layout:do_deploy \
    sophgo-fsbl:do_deploy \
    onekvm-nanokvm-boot-image:do_deploy \
    onekvm-nanokvm-image:do_image_complete \
    onekvm-recovery:do_deploy \
"

do_deploy() {
    sector_size=512
    disk_id=4f4b564d
    loader_start=1
    root_slot_size=262144

    fip=${DEPLOY_DIR_IMAGE}/fip-sophgo-${MACHINE}.bin
    fit_a=${DEPLOY_DIR_IMAGE}/onekvm-nanokvm-boot-a-${MACHINE}.itb
    recovery_zip=${DEPLOY_DIR_IMAGE}/onekvm-recovery.zip
    rootfs=${DEPLOY_DIR_IMAGE}/onekvm-nanokvm-image-${MACHINE}.rootfs.squashfs
    build_id_file=${DEPLOY_DIR_IMAGE}/onekvm-nanokvm-build-id

    for input in "$fip" "$fit_a" "$recovery_zip" "$rootfs" "$build_id_file"; do
        test -s "$input"
    done

    build_id=$(cat "$build_id_file")
    case "$build_id" in
        *[!A-Za-z0-9._-]*) exit 1 ;;
    esac
    rootfs_build_id=$(unsquashfs -processors 1 -cat "$rootfs" \
        usr/share/onekvm/build-id 2>/dev/null)
    test "$rootfs_build_id" = "$build_id"

    test "$(stat -Lc %s "$fit_a")" -lt 16777216
    fip_size=$(stat -Lc %s "$fip")
    fit_a_size=$(stat -Lc %s "$fit_a")
    recovery_zip_size=$(stat -Lc %s "$recovery_zip")
    payload_size=$(expr "$fip_size" + "$fit_a_size" + "$recovery_zip_size")
    # Size the release carrier from its files, with FAT/firstboot headroom.
    # Keep the carrier within the legacy 32 MiB loader limit; the firstboot
    # hook creates the installed 128 MiB boot partition on new layouts.
    loader_mib=$(expr \( "$payload_size" + 2097152 + 1048575 \) / 1048576)
    test "$loader_mib" -ge 16 || loader_mib=16
    test "$loader_mib" -le 32
    test "$loader_mib" -le 128
    loader_size=$(expr "$loader_mib" \* 2048)
    loader_bytes=$(expr "$loader_size" \* "$sector_size")
    root_a_start=$(expr \( "$loader_start" + "$loader_size" + 2047 \) / 2048 \* 2048)

    rootfs_size=$(stat -Lc %s "$rootfs")
    test "$rootfs_size" -le 134217728
    root_source_size=$(expr \( "$rootfs_size" + 511 \) / 512)
    root_source_bytes=$(expr "$root_source_size" \* 512)
    image_size=$(expr \( "$root_a_start" + "$root_source_size" \) \* 512)

    work_dir=${WORKDIR}/installer
    install -d "$work_dir"
    loader_image=$work_dir/loader.vfat
    uenv=$work_dir/uEnv.txt
    output_name=${MACHINE}-${DISTRO_VERSION}-r${ONEKVM_BUILD_REVISION}.img
    output=${DEPLOYDIR}/$output_name

    rm -f "$loader_image" "$uenv" "$output"
    truncate -s "$loader_bytes" "$loader_image"
    mkfs.vfat -F 16 -n OKVMLOADER "$loader_image"

    mcopy -i "$loader_image" "$fip" ::fip.bin
    mcopy -i "$loader_image" "$fit_a" ::boot.sd
    mcopy -i "$loader_image" "$recovery_zip" ::recovery.zip
    printf '128\n' | mcopy -i "$loader_image" - ::bootgrow
    # Slot selection lives in uEnv.txt, not the FIT's descriptive slot label.
    # Firstboot creates the independent B file from A in protected RAM before
    # rebuilding the partitions. Recovery uses the same A payload for .img.
    printf 'A\n' | mcopy -i "$loader_image" - ::bootclone

    # The console is a 115200 baud UART: kernel messages are written to it
    # synchronously, so only errors go there (the rest stay in the journal).
    # A fixed terminal type and size stop systemd from querying the console
    # at startup and waiting for a reply that a serial line never sends.
    cat >"$uenv" <<EOF
boot_slot=A
bootfile=boot.sd
root=root=/dev/mmcblk0p2 rootfstype=squashfs ro rootwait rauc.slot=A onekvm.build-id=$build_id
rauc_state_A=good
rauc_state_B=good
othbootargs=earlycon=sbi loglevel=4 riscv.fwsz=0x80000 systemd.show_status=auto systemd.tty.term.console=vt220 systemd.tty.rows.console=24 systemd.tty.columns.console=80 panic=10 overlayrootrwdev=/dev/mmcblk0p4 overlayrootfsflags=noatime
sdboot=mmc dev 0; fatload mmc 0:1 \${uImage_addr} \${bootfile}; if test \$? -eq 0; then setenv bootargs \${reserved_mem} \${root} \${mtdparts} console=\${consoledev},\${baudrate} \${othbootargs}; bootm \${uImage_addr}#config-sg2002_licheervnano_sd; fi
EOF
    # The vendor boot command imports an auto-sized text environment.  Keep a
    # NUL terminator so it cannot scan stale RAM beyond this file.
    printf '\0' >>"$uenv"
    mcopy -i "$loader_image" "$uenv" ::uEnv.txt
    printf '%s\n' "$build_id" | mcopy -i "$loader_image" - ::build-id-a
    printf '%s\n' "$build_id" | mcopy -i "$loader_image" - ::build-id-b
    fsck.vfat -n "$loader_image"

    policy_flag=""
    if unsquashfs -cat "$rootfs" usr/share/onekvm/network-policy-v1 >/dev/null 2>&1 && \
       unsquashfs -cat "$rootfs" usr/share/onekvm/extension-network-policy-v1 >/dev/null 2>&1; then
        policy_flag="--network-policy"
    fi
    python3 ${DEPLOY_DIR_IMAGE}/onekvm-build-storage-image.py $policy_flag ${ONEKVM_VERITY_ARG} \
        --profile nanokvm --boot "$loader_image" --rootfs "$rootfs" \
        --output "$output" --build-id "$build_id"
    sfdisk -d "$output" >"$output.sfdisk"

    cat >>"$output.manifest" <<EOF
build_id=$build_id
disk_id=0x$disk_id
image_size=$image_size
file_size=$(stat -Lc %s "$output")
trailer_size=512
trailer_offset=$image_size
fip_sha256=$(sha256sum "$fip" | awk '{print $1}')
fit_a_sha256=$(sha256sum "$fit_a" | awk '{print $1}')
fit_b_sha256=$(sha256sum "$fit_a" | awk '{print $1}')
boot_carrier_slots=A
boot_b_firstboot=copy-A
rootfs_sha256=$(sha256sum "$rootfs" | awk '{print $1}')
rootfs_a_partuuid=$disk_id-02
rootfs_b_partuuid=$disk_id-03
installer_rootfs_bytes=$rootfs_size
installer_rootfs_partition_bytes=$root_source_bytes
rootfs_slot_bytes=134217728
userdata_uuid=4f4b564d-0000-4000-8000-000000000004
first_boot_partitions=2
target_partitions=4
EOF

}

addtask deploy after do_compile
