#!/bin/sh
# Build a reproducible NanoKVM FIT image for one RAUC slot.

set -eu

usage() {
    echo "usage: $0 OUTPUT.itb KERNEL INITRAMFS DTB SLOT ROOT_PARTUUID BUILD_ID" >&2
    exit 2
}

[ "$#" -eq 7 ] || usage

output=$1
kernel=$2
initramfs=$3
dtb=$4
slot=$5
root_partuuid=$6
build_id=$7

case "$slot" in
    A|B) ;;
    *) usage ;;
esac

for input in "$kernel" "$initramfs" "$dtb"; do
    [ -s "$input" ] || {
        echo "missing FIT input: $input" >&2
        exit 1
    }
done

LZ4_BIN=${LZ4_BIN:-$(command -v lz4 2>/dev/null || true)}
[ -n "$LZ4_BIN" ] && [ -x "$LZ4_BIN" ] || {
    echo "missing lz4: $LZ4_BIN" >&2
    exit 1
}

MKIMAGE=${MKIMAGE:-$(command -v mkimage 2>/dev/null || true)}
DUMPIMAGE=${DUMPIMAGE:-$(command -v dumpimage 2>/dev/null || true)}
DTC=${DTC:-$(command -v dtc 2>/dev/null || true)}

[ -n "$MKIMAGE" ] && [ -x "$MKIMAGE" ] || {
    echo "missing mkimage: $MKIMAGE" >&2
    exit 1
}
[ -n "$DUMPIMAGE" ] && [ -x "$DUMPIMAGE" ] || {
    echo "missing dumpimage: $DUMPIMAGE" >&2
    exit 1
}
[ -n "$DTC" ] && [ -x "$DTC" ] || {
    echo "missing dtc: $DTC" >&2
    exit 1
}
PATH=$(dirname -- "$DTC"):$PATH
export PATH

output=$(readlink -m "$output")
mkdir -p "$(dirname -- "$output")"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT HUP INT TERM

# U-Boot accepts the modern LZ4 frame, unlike Linux's legacy initramfs format.
# Extra offline compression reduces SD reads and the release carrier size.
"$LZ4_BIN" -12 -z -c "$kernel" >"$work/Image.lz4"
cp "$initramfs" "$work/initramfs"
cp "$dtb" "$work/sg2002_licheervnano_sd.dtb"

cat >"$work/boot.its" <<EOF
/dts-v1/;

/ {
    description = "OneKVM NanoKVM slot $slot";
    #address-cells = <1>;

    images {
        kernel-1 {
            description = "OneKVM Linux $build_id";
            data = /incbin/("Image.lz4");
            type = "kernel";
            arch = "riscv";
            os = "linux";
            compression = "lz4";
            load = <0x80200000>;
            entry = <0x80200000>;
            hash-1 { algo = "sha256"; };
        };

        ramdisk-1 {
            description = "OneKVM initramfs";
            data = /incbin/("initramfs");
            type = "ramdisk";
            arch = "riscv";
            os = "linux";
            compression = "none";
            hash-1 { algo = "sha256"; };
        };

        fdt-sg2002_licheervnano_sd {
            description = "SG2002 LicheeRV Nano device tree";
            data = /incbin/("sg2002_licheervnano_sd.dtb");
            type = "flat_dt";
            arch = "riscv";
            compression = "none";
            hash-1 { algo = "sha256"; };
        };
    };

    configurations {
        default = "config-sg2002_licheervnano_sd";
        config-sg2002_licheervnano_sd {
            description = "OneKVM slot $slot root PARTUUID=$root_partuuid";
            kernel = "kernel-1";
            ramdisk = "ramdisk-1";
            fdt = "fdt-sg2002_licheervnano_sd";
        };
    };
};
EOF

(cd "$work" && "$MKIMAGE" -f boot.its "$output")

fit_size=$(stat -c %s "$output")
fit_limit=$((16 * 1024 * 1024))
[ "$fit_size" -lt "$fit_limit" ] || {
    echo "FIT exceeds the 16 MiB NanoKVM U-Boot window: $fit_size bytes" >&2
    exit 1
}

"$DUMPIMAGE" -l "$output" >"$output.list"
grep -q 'Load Address: 0x80200000' "$output.list"
grep -q 'Hash algo:.*sha256' "$output.list"
sha256sum "$output" >"$output.sha256"
echo "PASS: FIT slot $slot ($fit_size bytes, root=$root_partuuid)"
