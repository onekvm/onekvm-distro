#!/bin/sh
# Build the slot FIT (boot-a.itb, boot-b.itb) that OneKVM U-Boot
# (onekvm-picokvm-uboot) boots: unsigned, every image with a SHA-256 hash,
# data external to the FDT (mkimage -E -B 0x200 -p 0x1400).
#
# The kernel is the uncompressed Image (with its initramfs), stored gzip
# compressed; U-Boot unpacks it to KERNEL_LOAD (RAM base + TEXT_OFFSET),
# faster than the kernel unpacking an XZ zImage itself. U-Boot reads the FIT
# to 0x02000000, so the unpacked kernel must end below it. The DT loads at
# the 128 MiB mark Documentation/arch/arm/booting.rst suggests, which also
# ends the FIT window. The default configuration names the build in
# onekvm,build-id; U-Boot passes it to Linux as onekvm.build-id.

set -eu

usage() {
    echo "usage: $0 OUTPUT.img KERNEL DTB BUILD_ID" >&2
    exit 2
}

[ "$#" -eq 4 ] || usage

output=$1
kernel=$2
dtb=$3
build_id=$4

# U-Boot accepts up to 96 characters (PK_BUILD_ID_MAX).
case "$build_id" in
    ''|*[!A-Za-z0-9._-]*)
        echo "invalid build id: $build_id" >&2
        exit 1
        ;;
esac
[ "${#build_id}" -le 96 ] || {
    echo "build id longer than 96 characters: $build_id" >&2
    exit 1
}

for input in "$kernel" "$dtb"; do
    [ -s "$input" ] || {
        echo "missing FIT input: $input" >&2
        exit 1
    }
done

MKIMAGE=${MKIMAGE:-$(command -v mkimage 2>/dev/null || true)}
DTC=${DTC:-$(command -v dtc 2>/dev/null || true)}
PYTHON=${PYTHON:-$(command -v python3 2>/dev/null || true)}

[ -n "$MKIMAGE" ] && [ -x "$MKIMAGE" ] || {
    echo "missing mkimage: $MKIMAGE" >&2
    exit 1
}
[ -n "$DTC" ] && [ -x "$DTC" ] || {
    echo "missing dtc: $DTC" >&2
    exit 1
}
[ -n "$PYTHON" ] && [ -x "$PYTHON" ] || {
    echo "missing python3: $PYTHON" >&2
    exit 1
}
PATH=$(dirname -- "$DTC"):$PATH
export PATH

output=$(readlink -m "$output")
mkdir -p "$(dirname -- "$output")"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT HUP INT TERM

# deploy/Image is a symlink; plain stat reports the link text length.
kernel=$(readlink -f "$kernel")
dtb=$(readlink -f "$dtb")
kernel_bytes=$(stat -c %s "$kernel")
# An Image runs where it is linked: RAM base + TEXT_OFFSET. multi_v7
# platforms such as Meson move TEXT_OFFSET off 0x8000, so take _text from
# the kernel build.
builddir=${KERNEL_BUILDDIR:?set KERNEL_BUILDDIR to the kernel build directory}
text=$(awk '$3 == "_text" { print $1 }' "$builddir"/System.map-*)
page_offset=$(sed -n 's/^CONFIG_PAGE_OFFSET=//p' "$builddir/.config")
[ -n "$text" ] && [ -n "$page_offset" ] || {
    echo "no _text or CONFIG_PAGE_OFFSET in $builddir" >&2
    exit 1
}
kernel_load=$(printf '0x%08x' $((0x$text - page_offset)))
fdt_load=0x08300000
# RAM starts at 0; the kernel takes PHYS_OFFSET from where _text runs, so
# that address must be a TEXT_OFFSET (0x8000 past a 16 MiB boundary).
if [ $((kernel_load & 0xff00ffff)) -ne $((0x8000)) ]; then
    echo "_text at $kernel_load is not RAM base + TEXT_OFFSET" >&2
    exit 1
fi
# U-Boot reads the FIT to 0x02000000. Keep the Image, its BSS and 4 MiB of
# slack below it.
kernel_limit=$((0x02000000 - kernel_load - 0x00400000))
if [ "$kernel_bytes" -ge "$kernel_limit" ]; then
    echo "Image is $kernel_bytes bytes; it must stay below $kernel_limit" >&2
    exit 1
fi
gzip -9 -n -c "$kernel" >"$work/kernel"
cp "$dtb" "$work/fdt.dtb"

cat >"$work/boot.its" <<EOF
/dts-v1/;

/ {
    description = "OneKVM PicoKVM FIT $build_id";

    images {
        kernel {
            data = /incbin/("kernel");
            type = "kernel";
            arch = "arm";
            os = "linux";
            compression = "gzip";
            entry = <$kernel_load>;
            load = <$kernel_load>;
            hash {
                algo = "sha256";
            };
        };
        fdt {
            data = /incbin/("fdt.dtb");
            type = "flat_dt";
            arch = "arm";
            compression = "none";
            load = <$fdt_load>;
            hash {
                algo = "sha256";
            };
        };
    };

    configurations {
        default = "conf";
        conf {
            kernel = "kernel";
            fdt = "fdt";
            onekvm,build-id = "$build_id";
        };
    };
};
EOF

# -E external data, -B 512-byte alignment, -p fixed data offset.
(cd "$work" && "$MKIMAGE" -f boot.its -E -B 0x200 -p 0x1400 "$output")

"$PYTHON" - "$output" "$kernel_bytes" "$(stat -c %s "$work/kernel")" <<'PY'
import struct
import sys

path, kernel_bytes = sys.argv[1], int(sys.argv[2])
blob = open(path, "rb").read()
magic, totalsize = struct.unpack(">II", blob[:8])
if magic != 0xD00DFEED:
    raise SystemExit("FIT magic is not FDT: %#x" % magic)
if totalsize > 0x1400:
    raise SystemExit("FIT header does not end before its data: totalsize=%d" % totalsize)
if blob[0x1400:0x1403] != b"\x1f\x8b\x08":
    raise SystemExit("external kernel payload is not gzip")
# The gzip trailer holds the unpacked size; it must be the Image itself.
gzip_bytes = int(sys.argv[3])
unpacked = struct.unpack("<I", blob[0x1400 + gzip_bytes - 4:0x1400 + gzip_bytes])[0]
if unpacked != kernel_bytes:
    raise SystemExit("gzip kernel unpacks to %d bytes, Image is %d" % (unpacked, kernel_bytes))
PY

fit_size=$(stat -c %s "$output")
pad=$(( (512 - fit_size % 512) % 512 ))
if [ "$pad" -ne 0 ]; then
    dd if=/dev/zero bs=1 count="$pad" >>"$output" status=none
    fit_size=$(stat -c %s "$output")
fi
# The FIT window ends where bootm loads the DT.
fit_limit=$((fdt_load - 0x02000000))
[ "$fit_size" -le "$fit_limit" ] || {
    echo "FIT exceeds the U-Boot FIT window of $fit_limit bytes: $fit_size bytes" >&2
    exit 1
}
