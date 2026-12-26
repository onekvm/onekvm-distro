#!/bin/sh
# Read-only kTLS counters. Run on the device, then start a fresh HTTPS/WSS
# transfer from another host. No trace logging or service changes are needed.
set -eu
export LC_ALL=C
usage() {
    echo "Usage: sh measure-ktls-tx.sh [--rx] [seconds]" >&2
    exit 2
}
direction=tx
if [ "${1-}" = --rx ]; then
    direction=rx
    shift
fi
seconds=${1-10}
[ "$#" -le 1 ] || usage
case $seconds in ''|0*|*[!0-9]*) usage ;; esac

root=${KTLS_SYSROOT-}
tls=$root/proc/net/tls_stat
crypto=$root/proc/crypto
offload=$root/sys/class/misc/onekvm-crypto-offload
spacc=$root/sys/module/cvitek_spacc/parameters
eip130=$root/sys/class/misc/axera-eip130/device/stats
rx_selector=$root/sys/module/tls/parameters/onekvm_ce_rx

if [ -r "$crypto" ]; then
    awk -v direction="$direction" '
        $1 == "name" { selected = ($3 == "ctr(onekvm)" || $3 == "gcm(onekvm)") }
        selected && $1 == "driver" && (direction == "tx" || $3 == "gcm-rv1106-tls") {
            print "Registered provider", $3; seen = 1
        }
        END { if (!seen) print "No private OneKVM provider registered" }
    ' "$crypto"
else
    echo "Algorithm list unavailable"
fi
if [ ! -r "$tls" ]; then
    echo "Kernel TLS counters unavailable"
fi
if [ "$direction" = rx ] && [ -r "$rx_selector" ] && read -r enabled < "$rx_selector"; then
    printf 'RV1106 CE selection for new kTLS RX contexts: %s\n' "$enabled"
fi

read_device_counters() {
    for file
    do
        if [ -r "$file" ] && read -r value < "$file"; then
            printf '%s %s\n' "${file##*/}" "$value"
        fi
    done
}

read_ktls_counters() {
    if [ "$direction" = rx ]; then
        if [ -r "$tls" ]; then
            awk '$1 ~ /^Tls(CurrRxSw|RxSw|CurrRxDevice|RxDevice)$/ ||
                 $1 ~ /^TlsRxRekey(Ok|Error|Received)$/ ||
                 $1 ~ /^Tls(DecryptError|DecryptRetry|RxNoPadViolation)$/ {print $1, $2}' "$tls"
        fi
        read_device_counters "$offload"/ktls_rx_dma_calls "$offload"/ktls_rx_cached_calls \
            "$offload"/ktls_rx_sw_calls "$offload"/ktls_rx_errors "$offload"/ktls_rx_badmsg
    else
        if [ -r "$tls" ]; then
            awk '$1 ~ /^Tls(CurrTxSw|TxSw|CurrTxDevice|TxDevice)$/ ||
                 $1 ~ /^TlsTxRekey(Ok|Error)$/ {print $1, $2}' "$tls"
        fi
        read_device_counters "$offload"/ktls_dma_calls "$offload"/ktls_cached_calls \
            "$offload"/ktls_sw_calls "$offload"/ktls_errors \
            "$spacc"/dma_jobs "$spacc"/dma_timeouts "$spacc"/ctr_inplace
        # AX620E exposes one set of engine counters for the entire device.
        # Keep them distinct from the per-direction OneKVM TLS counters.
        if [ -r "$eip130" ]; then
            awk 'NF == 2 && $2 ~ /^[0-9]+$/ &&
                 $1 ~ /^(requests|bytes|errors|timeouts|poisoned|submissions|completions|unexpected_irqs|recoveries)$/ {
                     print "eip130_" $1, $2
                 }' "$eip130"
        fi
    fi
}

before=$(read_ktls_counters)
printf 'Start a new transfer now. Measuring for %s s.\n' "$seconds"
sleep "$seconds"
after=$(read_ktls_counters)
if [ "$direction" = tx ] && [ -r "$eip130" ]; then
    echo "EIP-130 counters cover all engine clients, including non-TLS traffic."
    # GCM instances can be created lazily by the first connection.
    if [ -r "$crypto" ]; then
        awk '$1 == "name" { algorithm = $3 }
             $1 == "driver" && (algorithm == "ctr(aes)" || algorithm == "gcm(aes)") {
                 print "Registered", algorithm, "driver", $3
             }' "$crypto"
    fi
fi
printf '%s\n---\n%s\n' "$before" "$after" | awk -v direction="$direction" '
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
        if (direction == "rx" && !("ktls_rx_dma_calls" in first && "ktls_rx_dma_calls" in last))
            print "OneKVM kTLS RX DMA counter unavailable"
        if (direction == "tx" && !("ktls_dma_calls" in first && "ktls_dma_calls" in last))
            print "OneKVM kTLS DMA counter unavailable"
    }
'
