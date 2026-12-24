#!/bin/sh
# Read-only kTLS TX counters. Run on the device, then start a fresh HTTPS/WSS
# transfer from another host. No trace logging or service changes are needed.
set -eu
export LC_ALL=C
seconds=${1-10}
usage() {
    echo "Usage: sh measure-ktls-tx.sh [seconds]" >&2
    exit 2
}
[ "$#" -le 1 ] || usage
case $seconds in ''|0*|*[!0-9]*) usage ;; esac

root=${KTLS_SYSROOT-}
tls=$root/proc/net/tls_stat
crypto=$root/proc/crypto
offload=$root/sys/class/misc/onekvm-crypto-offload
spacc=$root/sys/module/cvitek_spacc/parameters

if [ -r "$crypto" ]; then
    awk '
        $1 == "name" { selected = ($3 == "ctr(onekvm)" || $3 == "gcm(onekvm)") }
        selected && $1 == "driver" { print "Registered provider", $3; seen = 1 }
        END { if (!seen) print "No private OneKVM provider registered" }
    ' "$crypto"
else
    echo "Algorithm list unavailable"
fi
if [ ! -r "$tls" ]; then
    echo "Kernel TLS counters unavailable"
fi

read_ktls_counters() {
    if [ -r "$tls" ]; then
        awk '$1 ~ /^Tls(CurrTxSw|TxSw|CurrTxDevice|TxDevice|TxRekeyOk|TxRekeyError)$/ {print $1, $2}' "$tls"
    fi
    for file in "$offload"/ktls_dma_calls "$offload"/ktls_cached_calls \
        "$offload"/ktls_sw_calls "$offload"/ktls_errors \
        "$spacc"/dma_jobs "$spacc"/dma_timeouts "$spacc"/ctr_inplace
    do
        if [ -r "$file" ] && read -r value < "$file"; then
            printf '%s %s\n' "${file##*/}" "$value"
        fi
    done
}

before=$(read_ktls_counters)
printf 'Start a new transfer now. Measuring for %s s.\n' "$seconds"
sleep "$seconds"
after=$(read_ktls_counters)
printf '%s\n---\n%s\n' "$before" "$after" | awk '
    /^---$/ { second = 1; next }
    NF == 2 && $2 ~ /^[0-9]+$/ {
        if (!seen[$1]++) names[++n] = $1
        if (second) last[$1] = $2
        else first[$1] = $2
    }
    END {
        printf "%-22s %14s %14s %14s\n", "Counter", "Before", "After", "Delta"
        for (i = 1; i <= n; ++i) {
            k = names[i]
            a = (k in first) ? first[k] : "-"
            b = (k in last) ? last[k] : "-"
            if (a == "-" || b == "-") d = "unavailable"
            else if (b + 0 < a + 0 && k !~ /^TlsCurr/) d = "reset"
            else d = sprintf("%.0f", b - a)
            printf "%-22s %14s %14s %14s\n", k, a, b, d
        }
        if (!("ktls_dma_calls" in first && "ktls_dma_calls" in last))
            print "OneKVM kTLS DMA counter unavailable"
    }
'
