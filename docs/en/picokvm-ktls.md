# PicoKVM kTLS transmit offload

English | [简体中文](../zh/picokvm-ktls.md)

The RV1106 Crypto Engine v3 (CE) can encrypt outgoing TLS 1.2 and 1.3 records
over TCP with AES-128-GCM and AES-256-GCM. OpenSSL handles negotiation and
KeyUpdate. Linux kTLS manages transmit sequence numbers, framing and record
splitting. OpenSSL still handles receive traffic. This path preserves the
WebRTC SRTP protocol and device permissions.

## Requirements

- The [PicoKVM kernel recipe](../../meta-luckfox/meta-picokvm/recipes-kernel/linux/linux-rv1106_6.18.bb)
  uses the shared `onekvm-ktls-tx.inc` and the board-specific
  [CE patch](../../meta-luckfox/meta-picokvm/recipes-kernel/linux/linux-rv1106/0004-crypto-rockchip-gcm-for-ktls-tx.patch).
  Check for `CONFIG_TLS=y` and `CONFIG_CRYPTO_DEV_ROCKCHIP_V3=y`. Use a
  matching kernel and module set.
- Build target OpenSSL with `enable-ktls`. Applications must request kTLS.
  Check that the installed [Core build](core-prebuilt.md) supports
  `ONEKVM_KTLS_TX` before using the settings below. Updating the kernel
  and library alone leaves the application's TLS policy unchanged.
- When the CE advertises GCM support, the driver registers the private
  algorithm `gcm(onekvm)` as `gcm-rv1106-tls`. Only the kTLS AES-GCM
  transmit path selects it. The priority of the general `gcm(aes)`
  implementation stays unchanged.

Core builds with automatic selection check `/proc/net/tls_stat` and
`/proc/crypto` when the HTTPS listener starts. The table describes those
builds. Older builds may require explicit opt-in.

| Core mode | Effect on new connections |
| --- | --- |
| Unset with kTLS and `gcm(onekvm)` available | Request kTLS TX and prefer AES-128-GCM, then AES-256-GCM, then ChaCha20-Poly1305 |
| Unset when either prerequisite is missing | OpenSSL processes TLS records in userspace and prefers ChaCha20-Poly1305 |
| `off` or an unknown value | Force userspace TLS with ChaCha20-Poly1305 first |
| `on` or `1` | Request kTLS TX and keep ChaCha20-Poly1305 first |
| `prefer-aes` | Request kTLS TX and prefer AES-128-GCM, then AES-256-GCM, keeping ChaCha20-Poly1305 available |

Clients that only offer ChaCha20 can still connect. If OpenSSL cannot enable
kTLS, it keeps processing records in userspace. When kTLS is active but the
private algorithm is unavailable, Linux can use generic GCM. Check driver
counters to determine whether the CE handled requests.

To test an override, create a temporary `.conf` file as an administrator
under `/run/systemd/system/onekvm.service.d/`. Set
`Environment=ONEKVM_KTLS_TX=prefer-aes` under `[Service]`. Remove only that
file to restore the previous policy. After each change, run
`systemctl daemon-reload` and `systemctl restart onekvm.service`. Restarting
disconnects existing clients. Reconnect to check the negotiated suite.

Build a matching kernel and module set in `onekvm-distro`. For a complete
image, replace `build kernel` with `build image sd`. Deploy boot files,
root filesystem and modules with matching build identifiers.

```sh
make ONEKVM_MACHINE=onekvm-picokvm config show
make ONEKVM_MACHINE=onekvm-picokvm build kernel
```

## Records and concurrency

The DMA threshold defaults to **one byte** and applies to the `cryptlen` of
each AEAD request. Read it at `/sys/module/rk_crypto_v3/parameters/ktls_dma_min`.
TLS 1.3 includes the inner content type in the encrypted length, adding one
byte to an unpadded record. A 65536-byte write typically produces four 16 KiB
records. Short final fragments and protected control records can also use the
CE, so DMA counts can exceed the number of application writes.

The private implementation uses the CE for nonempty encryption requests
that can sleep, meet the threshold and fit within 20 KiB, with at most
256 bytes of additional authenticated data (AAD) and a 16-byte tag.
Other requests and decryption use synchronous software GCM. The driver reuses
the 20 KiB SRTP input buffer. Each CE also tries to allocate one 20 KiB
cacheable output buffer for kTLS. Requests with a `cryptlen` of at least
2048 bytes use it, with cache synchronization when ownership passes between
the CPU and CE. For unpadded records, that corresponds to 2048 application
bytes in TLS 1.2 and 2047 in TLS 1.3. For smaller requests or if allocation
fails, the CE still encrypts through the existing 20 KiB coherent output
buffer. SRTP buffer selection stays unchanged. Each TLS context holds its
own key and software transform state. Scatterlist copies, polling and
cleanup still consume CPU time.

The SRTP device `/dev/onekvm-crypto-offload` remains root-only with mode
`0600`. Key changes and entire batches on the same file description are
serialized. Both transmit paths hold a common lock while accessing the engine
and shared buffers. Copies to and from userspace happen outside that lock.
A CE transfer failure returns an error to the caller without retrying that
record. A reset timeout disables the CE. Subsequent kTLS requests use software
and SRTP hardware requests return an error.

## Verifying the active path

Copy the [counter script](../../scripts/measure-ktls-tx.sh) to the device
and run `sh measure-ktls-tx.sh 10`. At the prompt, start a new HTTPS
connection on another host and download a large file. The script reads
counters and reports deltas after 10 seconds. A connection that closes
during this interval can leave the `TlsCurrTxSw` delta at zero. Check the
cumulative `TlsTxSw` and DMA counts too. Missing counters are reported as
`unavailable`.

Sample before a transfer, while the connection is live and after it closes
in an exclusive test window. Driver counters are system-wide. Use differences
within a single boot. For large AES-GCM transfers, verify that
`TlsCurrTxSw` increases while the connection is open, `ktls_dma_calls`
grows during transfer and `ktls_errors` stays unchanged. To check the cacheable
path, send a 16 KiB record and compare the two DMA counters. If only
`ktls_dma_calls` rises, the CE used its coherent buffer. Short records and
an unavailable cacheable buffer can both produce this result.

```sh
grep -A5 'gcm(onekvm)' /proc/crypto
cat /proc/net/tls_stat
cat /sys/module/rk_crypto_v3/parameters/ktls_dma_min
cd /sys/class/misc/onekvm-crypto-offload
for name in ktls_dma_calls ktls_cached_calls ktls_sw_calls ktls_errors tx_packets tx_errors
do
    printf '%s ' "$name"
    cat "$name"
done
```

| Counter | Meaning |
| --- | --- |
| `TlsCurrTxSw`, `TlsTxSw` | Active connections and cumulative activations of the Linux software TLS record layer. This layer can invoke the on-chip CE |
| `TlsTxRekeyOk`, `TlsTxRekeyError` | Successful and failed kTLS transmit key updates |
| `ktls_dma_calls` | Requests successfully completed through the CE by the private algorithm |
| `ktls_cached_calls` | Successful requests using the cacheable output buffer, included in `ktls_dma_calls` |
| `ktls_sw_calls` | Requests the private algorithm sent to software. Userspace TLS and direct generic GCM selections are excluded |
| `ktls_errors` | Errors returned after entering the CE path. Also inspect `dmesg` for DMA or reset failures |
| `tx_packets`, `tx_errors` | Counters for the existing SRTP ioctl path, separate from kTLS |

Keep the protocol, cipher suite and payload volume fixed across at least
three interleaved runs. Record client goodput, system and process CPU usage,
RSS and time to receive a full response. Use random data with stream and
block identifiers to detect reordering, duplication, truncation and extra
bytes. Cover sizes 1–65536, record boundaries, unaligned buffers, concurrent
streams and TLS 1.3 KeyUpdate. Also exercise simultaneous SRTP and kTLS
transmission. Report unconstrained cipher negotiation separately because
ChaCha20 alone can approach the limit of a 100 Mb/s link.
