# PicoKVM kTLS transmit and receive offload

English | [简体中文](../zh/picokvm-ktls.md)

The RV1106 Crypto Engine v3 (CE) can encrypt and authenticate outgoing
TLS 1.2 and 1.3 records over TCP and authenticate and decrypt incoming ones.
It supports AES-128-GCM and AES-256-GCM. On PicoKVM, downloads use transmit
(TX) and uploads use receive (RX). Applications can request kTLS separately
for each direction. OpenSSL handles negotiation and KeyUpdate. Linux kTLS
manages records and sequence numbers for each enabled direction. The WebRTC
SRTP protocol and device permissions stay unchanged.

## Requirements

- The [PicoKVM kernel recipe](../../meta-luckfox/meta-picokvm/recipes-kernel/linux/linux-rv1106_6.18.bb)
  uses the shared `onekvm-ktls-tx.inc` and applies the board-specific
  [TX patch](../../meta-luckfox/meta-picokvm/recipes-kernel/linux/linux-rv1106/0004-crypto-rockchip-gcm-for-ktls-tx.patch)
  followed by the [RX patch](../../meta-luckfox/meta-picokvm/recipes-kernel/linux/linux-rv1106/0005-crypto-rockchip-gcm-for-ktls-rx.patch).
  Check for `CONFIG_TLS=y` and `CONFIG_CRYPTO_DEV_ROCKCHIP_V3=y`. Use a
  matching kernel and module set.
- Build target OpenSSL with `enable-ktls`. Applications must request kTLS.
  Check that the installed [Core build](core-prebuilt.md) supports
  `ONEKVM_KTLS_TX` before using the settings below. Updating the kernel
  and library alone leaves the application's TLS policy unchanged.
- When the CE advertises GCM support, the driver registers the private
  algorithm `gcm(onekvm)` as `gcm-rv1106-tls`. The priority of the general
  `gcm(aes)` implementation stays unchanged. Older TX-only kernels register
  the same name. Check the receive counters below to confirm RX offload.

## Application and receive policy

Core builds that request only TX still use OpenSSL for reception. On builds
with [Core receive offload](ktls-tx.md), choose a transmit policy below
that allows a kTLS attempt, set `ONEKVM_KTLS_RX=on` or `1`, and restart the
service. `ONEKVM_KTLS_TX=off` disables both directions. To keep TX enabled
and return to userspace reception, remove the RX option or set
`ONEKVM_KTLS_RX=off` if another setting enables it. Reload systemd and
restart the service after each change. A positive result from OpenSSL's
`BIO_get_ktls_recv(SSL_get_rbio(ssl))` after the handshake confirms
kernel reception.

By default, PicoKVM selects the synchronous RV1106 driver when kTLS installs
the first AES-GCM receive key. If the driver is unavailable, Linux selects
generic GCM. As root, read `/sys/module/tls/parameters/onekvm_ce_rx`. Write
`N` to select generic GCM for new kTLS RX contexts or `Y` to prefer the CE.
Restore the previous value after testing. Existing contexts keep their
provider across KeyUpdate. For userspace decryption, disable kTLS RX in
the application for that connection.

## Core transmit policy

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

The DMA threshold defaults to **one byte** of encrypted data per record,
excluding the authentication tag in both directions. Read it at
`/sys/module/rk_crypto_v3/parameters/ktls_dma_min`.
TLS 1.3 includes the inner content type in the encrypted length, adding one
byte to an unpadded record. A 65536-byte write typically produces four 16 KiB
records. Short final fragments and protected control records can also use the
CE, so DMA counts can exceed the number of application writes.

The private implementation uses the CE for nonempty requests
that can sleep, meet the threshold and fit within 20 KiB, with at most
256 bytes of additional authenticated data (AAD) and a 16-byte tag.
Only the synchronous `recvmsg` path permits receive requests to sleep.
Other requests use synchronous software GCM.

During hardware decryption the plaintext stays in a private DMA buffer.
The driver compares the full 16-byte authentication tag in constant time
before writing to the destination pages. If the tags differ, it returns
`EBADMSG` and leaves those pages unchanged.

The driver reuses the 20 KiB SRTP input buffer. Each CE also tries to allocate
one 20 KiB cacheable output buffer for kTLS. Encrypted payloads of at least
2048 bytes use it, with cache synchronization when ownership passes between
the CPU and CE. For unpadded records, that corresponds to 2048 application
bytes in TLS 1.2 and 2047 in TLS 1.3. For smaller requests or if allocation
fails, the CE still handles both directions with the 20 KiB coherent output
buffer. SRTP buffer selection stays unchanged. Each TLS context holds its
own key and software transform state. Scatterlist copies, polling and
cleanup still consume CPU time.

The SRTP device `/dev/onekvm-crypto-offload` remains root-only with mode
`0600`. Key changes and entire batches on the same file description are
serialized. SRTP TX and both kTLS directions share a lock while accessing the
engine and shared buffers. SRTP userspace copies happen outside that lock.
A CE transfer failure returns an error to the caller without retrying that
record. A reset timeout disables the CE. Subsequent kTLS requests use software
and SRTP hardware requests return an error.

## Verifying the active path

Copy the [counter script](../../scripts/measure-ktls-tx.sh) to the device
and choose a direction. At the prompt, open a fresh TLS connection from
another host and transfer a large file. The read-only script reports
counter changes after 10 seconds.

| Direction | Device command | Evidence of hardware use |
| --- | --- | --- |
| Download | `sh measure-ktls-tx.sh 10` | Both `TlsTxSw` and `ktls_dma_calls` increase |
| Upload | `sh measure-ktls-tx.sh --rx 10` | Both `TlsRxSw` and `ktls_rx_dma_calls` increase |

If the connection closes during the interval, the active connection count
can return to its initial value. A rise in `TlsRxSw` alone only confirms
kernel reception. For a successful upload, check that `TlsDecryptError`,
`ktls_rx_badmsg` and `ktls_rx_errors` stay unchanged. The script reports
missing DMA counters as `unavailable`.

The DMA total and the number of successful requests using the cacheable
output buffer are read separately. Requests can finish between reads, so
the second count can increase by more than the total over a sampled
interval. To compare them,
take two readings before opening the connection and two after closing it.
Check that each pair is stable and no other TLS traffic is present.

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
cat /sys/module/tls/parameters/onekvm_ce_rx
cd /sys/class/misc/onekvm-crypto-offload
for name in ktls_dma_calls ktls_cached_calls ktls_sw_calls ktls_errors \
    ktls_rx_dma_calls ktls_rx_cached_calls ktls_rx_sw_calls ktls_rx_errors \
    ktls_rx_badmsg tx_packets tx_errors
do
    printf '%s ' "$name"
    cat "$name"
done
```

| Counter | Meaning |
| --- | --- |
| `TlsCurrTxSw`, `TlsCurrRxSw` | Active TX and RX connections using the Linux software TLS record layer. This layer can invoke the on-chip CE |
| `TlsTxSw`, `TlsRxSw` | Cumulative activations in each direction |
| `TlsTxRekeyOk`, `TlsTxRekeyError`, `TlsRxRekeyOk`, `TlsRxRekeyError` | Successful and failed key updates in each direction |
| `ktls_dma_calls`, `ktls_rx_dma_calls` | Successful CE transmit and receive requests |
| `ktls_cached_calls`, `ktls_rx_cached_calls` | Successful requests using the cacheable output buffer, included in the corresponding DMA count |
| `ktls_sw_calls`, `ktls_rx_sw_calls` | Requests the private algorithm sent to software. Userspace TLS and direct generic GCM selections are excluded |
| `ktls_rx_badmsg` | Authentication tag mismatches after CE decryption |
| `ktls_errors`, `ktls_rx_errors` | Other CE path errors. Also inspect `dmesg` for DMA or reset failures |
| `tx_packets`, `tx_errors` | Counters for the existing SRTP ioctl path, separate from kTLS |

Keep the protocol, cipher suite and payload volume fixed across at least
three interleaved runs. Record receiver goodput, system and process CPU usage,
RSS and time to receive a full response. Use random data with stream and
block identifiers to detect reordering, duplication, truncation and extra
bytes. Cover sizes 1–65536, record boundaries, unaligned buffers, concurrent
streams and TLS 1.3 KeyUpdate. Include padded TLS 1.3 records and verify
separately that failed authentication leaves the destination unchanged.
Also exercise SRTP transmission alongside kTLS TX and RX. Report unrestricted
cipher negotiation separately because ChaCha20 alone can approach the limit
of a 100 Mb/s link.
