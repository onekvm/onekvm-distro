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
- Build target OpenSSL with `enable-ktls` and use a Core build that supports
  `ONEKVM_KTLS_TX`. As an administrator, create a temporary `.conf` file in
  `/run/systemd/system/onekvm.service.d/` with
  `Environment=ONEKVM_KTLS_TX=prefer-aes` under `[Service]`. Remove only
  that file after testing. After each change, run `systemctl daemon-reload`
  and `systemctl restart onekvm.service`. Restarting disconnects clients.
  Check the negotiated cipher suite after reconnecting.
- When the CE advertises GCM support, the driver registers the private
  algorithm `gcm(onekvm)` as `gcm-rv1106-tls`. Only the kTLS AES-GCM
  transmit path selects it. The priority of the general `gcm(aes)`
  implementation stays unchanged.

| Core mode | Effect on new connections |
| --- | --- |
| Unset or `off` | OpenSSL processes TLS records in userspace and prefers ChaCha20-Poly1305 |
| `on` or `1` | Request kTLS TX and keep ChaCha20-Poly1305 first |
| `prefer-aes` | Request kTLS TX and prefer AES-128-GCM, then AES-256-GCM, keeping ChaCha20-Poly1305 available |

Clients that only offer ChaCha20 can still connect. If OpenSSL cannot enable
kTLS, it keeps processing records in userspace. When kTLS is active but the
private algorithm is unavailable, Linux can use generic GCM. Check driver
counters to determine whether the CE handled requests.

To build a PicoKVM SD image with the local Core worktree, check the machine
and debug sources first. Run these commands in `onekvm-distro`. To check only
the kernel and modules, replace `build image sd` with `build kernel` in the
second command. Deploy boot files, root filesystem and modules with matching
build identifiers.

```sh
ONEKVM_DEBUG_WORKTREES=onekvm-core make ONEKVM_MACHINE=onekvm-picokvm config show
ONEKVM_DEBUG_WORKTREES=onekvm-core make ONEKVM_MACHINE=onekvm-picokvm build image sd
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
the separate 20 KiB input and output DMA buffers already allocated for SRTP.
Each TLS context also holds its own key and software transform state. Scatterlist
copies, polling and cleanup still consume CPU time.

The SRTP device `/dev/onekvm-crypto-offload` remains root-only with mode
`0600`. Key changes and entire batches on the same file description are
serialized. Both transmit paths hold a common lock while accessing the engine
and shared buffers. Copies to and from userspace happen outside that lock.
A CE transfer failure returns an error to the caller without retrying that
record. A reset timeout disables the CE. Subsequent kTLS requests use software
and SRTP hardware requests return an error.

## Verifying the active path

Sample before a transfer, while the connection is live and after it closes
in an exclusive test window. Driver counters are system-wide. Use differences
within a single boot. For large AES-GCM transfers, verify that
`TlsCurrTxSw` increases while the connection is open, `ktls_dma_calls`
grows during transfer and `ktls_errors` stays unchanged.

```sh
grep -A5 'gcm(onekvm)' /proc/crypto
cat /proc/net/tls_stat
cat /sys/module/rk_crypto_v3/parameters/ktls_dma_min
cd /sys/class/misc/onekvm-crypto-offload
for name in ktls_dma_calls ktls_sw_calls ktls_errors tx_packets tx_errors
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
