"""Packages excluded from extension feeds.

Keep optional tools, extension runtimes and ABI-checked optional kernel modules
available. Removing a system package from an existing feed is a policy migration,
not an accidental partial publication.
"""

from fnmatch import fnmatchcase

WITHDRAWN_PACKAGES = (
    "onekvm-extension-cloud",
    "ffmpeg", "ffmpeg-*",
    "libavcodec*", "libavdevice*", "libavfilter*", "libavformat*", "libavutil*",
    "libswresample*", "libswscale*",
)

SYSTEM_IMAGE_PACKAGES = (
    "onekvm-core*", "onekvm-cli*", "onekvm-ui*",
    "onekvm-extension-host*", "onekvm-plugin-manager*",
    "onekvm-extension-nanokvm-oled-dbus",
    "onekvm-video-*", "onekvm-device-*", "onekvm-machine-*",
    "onekvm-screen-*", "onekvm-capture-firmware*",
    "onekvm-persistence*", "onekvm-watchdog*", "onekvm-recovery*",
    "onekvm-storage-*", "onekvm-rauc-*", "onekvm-adb*",
    "onekvm-initramfs-*", "onekvm-nanokvm-*", "onekvm-systemd-*",
    "onekvm-zram*", "onekvm-feed-key*", "onekvm-package-manager-*",
    "kernel", "kernel-image*", "kernel-base*", "kernel-vmlinux*", "kernel-fitimage*",
    "u-boot*", "ax620e-spl*", "ax620e-uboot*",
    "base-files", "base-passwd", "busybox", "busybox-*",
    "systemd", "systemd-conf*", "systemd-networkd", "systemd-resolved",
    "systemd-timesyncd", "systemd-udev*", "udev", "udev-*",
    "opkg", "opkg-arch-config*", "libopkg*",
    "rauc", "rauc-conf*", "rauc-service", "rauc-mark-good", "rauc-recovery*",
)


def system_image_only(name):
    return any(fnmatchcase(name, pattern) for pattern in SYSTEM_IMAGE_PACKAGES)


def withdrawn_from_feed(name):
    return any(fnmatchcase(name, pattern) for pattern in WITHDRAWN_PACKAGES)


if __name__ == "__main__":
    # Emit a shell predicate from the same policy used by transition validation.
    # Patterns are trusted constants above, never package or environment input.
    print('is_system_image_package() { case "$1" in')
    print('|'.join(SYSTEM_IMAGE_PACKAGES) + ') return 0 ;;')
    print('*) return 1 ;; esac; }')
    print('is_withdrawn_package() { case "$1" in')
    print('|'.join(WITHDRAWN_PACKAGES) + ') return 0 ;;')
    print('*) return 1 ;; esac; }')
