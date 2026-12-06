# AX620E NFS roots list only the virtual filesystems: the kernel mounts the
# NFS root, which has no overlay and no /tmp size limit.
ONEKVM_NFS_ROOT_CLASS ??= ""
ONEKVM_NFS_ROOT_CLASS:ax620e = "onekvm-device-root"
inherit_defer ${ONEKVM_NFS_ROOT_CLASS}
ONEKVM_ROOT_OVERLAY:ax620e = "0"
ONEKVM_FSTAB_TMP_SIZE:ax620e = ""
