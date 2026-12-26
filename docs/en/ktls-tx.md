# kTLS transmission in Core

English | [简体中文](../zh/ktls-tx.md)

Core can delegate TLS record transmission for HTTPS and WSS to Linux.
OpenSSL manages handshakes, certificates and TLS 1.3 key updates. It also
handles reception by default. Core builds with receive offload can request
both directions. WebRTC DTLS/SRTP and TLS terminated at a reverse proxy
have separate paths.

## Requirements and activation

Build the target OpenSSL with `enable-ktls`. The running kernel needs
`CONFIG_TLS` and algorithms for the negotiated suite. Check that the
[prebuilt Core](core-prebuilt.md) supports `ONEKVM_KTLS_TX`. Updating the
kernel and libraries alone leaves an older application's TLS policy unchanged.

The [shared kernel configuration](../../meta-onekvm-bsp/recipes-kernel/linux/files/onekvm-kernel-modules.cfg)
uses `CONFIG_TLS=y` to build the TLS record layer into the kernel. On devices
that expose `/proc/config.gz`, run `zcat /proc/config.gz | grep -w CONFIG_TLS`
to check the running configuration.

For `CONFIG_TLS=m`, include the matching `kernel-module-tls` package and its
dependencies in the image. Load `tls` before Core starts so automatic
detection can see `/proc/net/tls_stat`. A `modules-load.d` entry schedules
the load at boot. Configure package installation separately. For a temporary
trial with matching modules already installed, run `modprobe tls` and check
that `/proc/net/tls_stat` is readable before restarting the service as shown
below. Once loaded, the module exposes the same TLS interface as a built-in kernel.

A kernel built with TLS disabled lacks supporting code and may have a
different network structure layout.
Upgrade the kernel and its module set together even if `uname -r` is unchanged.

For SG2002, use a [CryptoDMA module](https://github.com/onekvm/linux-sg2002-cryptodma)
that registers `ctr-sg2002-tls`. A recipe pinned to a version without this
provider cannot offload AES-CTR for kTLS. To test a newer driver, check it
out next to this repository and run the command below from the distro root.
The override selects the local driver for this build only. Install the
matching kernel, boot files, modules, libraries and Core using the board's
normal update procedure.

```sh
ONEKVM_DEBUG_WORKTREES=linux-sg2002-cryptodma \
  make ONEKVM_MACHINE=onekvm-nanokvm build package \
  linux-sophgo onekvm-device-nanokvm-boot \
  onekvm-device-nanokvm-kernel-module-spacc-offload openssl onekvm-core
```

| `ONEKVM_KTLS_TX` | Behavior on new connections |
| --- | --- |
| Unset on Core with auto-detection | Use `prefer-aes` when kTLS and a private provider are available, otherwise use `off` |
| `off` | Userspace TLS with ChaCha20 first |
| `on` or `1` | Try kTLS with the existing suite order. Clients may still negotiate ChaCha20. |
| `prefer-aes` | Try kTLS with AES-128-GCM first, followed by AES-256-GCM and ChaCha20 |

Core versions with auto-detection check for `/proc/net/tls_stat` and a
`ctr(onekvm)` or `gcm(onekvm)` entry in `/proc/crypto` when starting the
HTTPS listener. Restart `onekvm.service` to detect a driver loaded later.
Boards with only a general-purpose `gcm(aes)` provider can select an
explicit mode for testing. Unknown values select `off`. Remove the variable
for auto-detection. Set `off` explicitly for the baseline.

Auto-detection checks the kernel and registered algorithms only. An older
OpenSSL built without kTLS may negotiate AES-GCM and still handle every
record in userspace. Update both `libssl3` and `libcrypto3`, then restart Core.
Different builds can have identical package versions. For a debug deployment,
run this on the device and compare the SHA-256 values of the files visible to
the service with the corresponding files extracted from the new IPKs.

```sh
pid=$(systemctl show onekvm.service -p MainPID --value)
test "$pid" -gt 0 &&
  sha256sum "/proc/$pid/root/usr/lib/libssl.so.3" "/proc/$pid/root/usr/lib/libcrypto.so.3"
```

Check the transmit and engine counters below on a new connection.
To force a temporary fallback, replace `prefer-aes` with `off` below and
use the same reload and restart commands.

The commands below require administrator access on the device. Each service
restart disconnects clients. Rebooting clears the temporary setting. On a
device with the matching kernel, modules, libraries and Core, enable the AES
preference for the test.

```sh
mkdir -p /run/systemd/system/onekvm.service.d
printf '%s\n' '[Service]' 'Environment=ONEKVM_KTLS_TX=prefer-aes' \
  > /run/systemd/system/onekvm.service.d/90-ktls-tx.conf
systemctl daemon-reload
systemctl restart onekvm.service
```

Open a new HTTPS or WSS connection and transfer a substantial payload.
Remove the test override afterwards to restore the previous policy.
Auto-detection may still prefer AES if a private driver is loaded.

```sh
rm -f /run/systemd/system/onekvm.service.d/90-ktls-tx.conf
systemctl daemon-reload
systemctl restart onekvm.service
```

### Optional receive offload

Check that the installed Core build supports `ONEKVM_KTLS_RX`. TX-only
builds continue to receive through OpenSSL. The policy in the table above
must allow a kTLS TX attempt. `ONEKVM_KTLS_TX=off` disables both directions.

To test uploads, keep `Environment=ONEKVM_KTLS_TX=prefer-aes` in the
temporary drop-in above and add `Environment=ONEKVM_KTLS_RX=on` on a new line.
Reload systemd, restart the service and open a new connection. Both `on`
and `1` request kernel reception. An unset variable or any other value
keeps reception in OpenSSL. This option leaves the suite order unchanged.

The negotiated suite and runtime support determine which directions the
kernel can handle. Check each direction separately and use board-specific
driver counters to confirm hardware use. For an upload example, see
[PicoKVM TX and RX verification](picokvm-ktls.md). An authentication
failure on receive terminates the connection.

## Verification

| Evidence | What it establishes |
| --- | --- |
| Core debug fields `cipher`, `ktls_tx` and, on builds with RX support, `ktls_rx` | The negotiated suite and which directions OpenSSL handed to the kernel for this connection |
| `TlsTxSw` and `TlsCurrTxSw` in `/proc/net/tls_stat` | Cumulative and active connections sending through the kernel software record layer in this network namespace |
| `TlsRxSw` and `TlsCurrRxSw` in `/proc/net/tls_stat` | Cumulative and active connections receiving through the kernel software record layer |
| `/proc/crypto` | Registered algorithms and template instances. This alone cannot establish hardware use on a connection. |
| Changes in driver counters across a transfer | Requests the driver handled, software fallback and errors |

When kTLS is unavailable, OpenSSL can retain userspace processing at
handshake time. The kernel may also use generic software algorithms. Compare
the same suite first, then compare with the original default. Match delivered
bitrates when comparing CPU usage. Enabling kTLS alone does not guarantee
a CPU reduction.

### Check automatic selection with one connection

Run the [connection check](../../scripts/check-ktls-tx.py) on a host with Python 3 and
OpenSSH. Wait until other TLS transfers on the device have finished. Use a trusted
noninteractive SSH destination for `DEVICE` and the direct Core HTTPS address on the
same device for `ADDRESS`. Set `CERT_NAME` to a name on the HTTPS certificate and
`TRUSTED_CERT` to a trusted public certificate or CA file in PEM format. Omit
`--cafile` for system trust. Use `--port` for HTTPS ports other than 443.

```sh
python3 scripts/check-ktls-tx.py DEVICE ADDRESS --server-name CERT_NAME --cafile TRUSTED_CERT
```

The script requests the homepage once without login credentials during a six-second
counter sample. It leaves the service configuration unchanged. It prints `hardware`
and exits with 0 only when it observes one new kernel software TX connection,
an increase in dedicated DMA calls and no reported errors. Exit 1 indicates a mode,
library, driver or traffic condition to check. Exit 2 means the command or request
failed. `kernel-only` confirms kTLS without confirming hardware use. Run again with
`--aes128` to check TLS 1.2 AES-128-GCM separately. Counts include handshake and
control records. They cannot establish throughput or the fraction of data offloaded.

Clients can use different paths on the same device. OpenSSL 3.5.9 requires
the default 16 KiB maximum fragment length for kTLS TX. A client negotiating
512, 1024, 2048 or 4096 bytes through `max_fragment_length` can continue
using AES-GCM in userspace. Short application writes alone leave this limit
unchanged. Check the counters on a new connection from the actual client.

### Measure a transfer

From the repository root, run the [read-only probe](../../scripts/measure-ktls-tx.sh).
Replace `DEVICE` with the configured SSH destination. At the prompt, open a
fresh HTTPS or WSS connection directly to Core from another host and transfer
a large payload. This samples for 15 seconds without installing files or
restarting services.

```sh
ssh DEVICE 'sh -s -- 15' < scripts/measure-ktls-tx.sh
```

With other TLS traffic idle, an increase in `TlsTxSw` confirms a new kernel
TX connection. Look for a simultaneous increase in `ktls_dma_calls` to confirm
use of the private engine. Check for increases in `ktls_errors` and
`dma_timeouts`. A connection that closes before the second sample can leave
`TlsCurrTxSw` unchanged. An unavailable counter gives no evidence of engine
activity. Keep the drivers loaded throughout the test. A decrease in a
cumulative counter displays `reset`. Repeat the test after the driver stabilizes.

## Machines and providers

| Machine | How to verify transmission |
| --- | --- |
| NanoKVM SG2002 | Check the private CTR provider, GHASH and CryptoDMA counters below |
| PicoKVM RV1106 | Follow the [PicoKVM kTLS guide](picokvm-ktls.md) for the separate CE counters and fallback conditions |
| NanoKVM Pro / Go | Check the standard GCM implementation and the device-wide EIP-130 counters below |

A new board can use an existing kernel `gcm(aes)` implementation. For
TX-only hardware, include `onekvm-ktls-tx.inc` in the board kernel recipe
and register `gcm(onekvm)` or the GCM template's `ctr(onekvm)` when the
driver meets the hardware requirements. Existing connections retain their
algorithm instances. Reconnect after registration and also verify the
generic path with the provider disabled.

### AX620E and EIP-130

The Axera driver registers `ctr(aes)`. This name alone leaves Core's automatic
policy off. To test with AES, select `prefer-aes` and start a new direct
connection. Verify the negotiated cipher and `TlsTxSw` first.

When `/sys/class/misc/axera-eip130/device/stats` is readable, the transmit
probe also prints the registered AES-CTR and GCM drivers after the transfer.
Linux may create the GCM instance on first use. In an implementation such as
`gcm_base(axera-eip130-ctr,ghash-generic)`, the engine supplies CTR and the
CPU handles GHASH. A registered driver alone cannot identify the implementation
used by a particular connection.

Observe `eip130_requests`, `eip130_bytes`, `eip130_submissions` and
`eip130_completions` with other engine clients idle. Compare against a
userspace transfer of the same file and cipher. The first two counters
measure successful cipher requests and their byte counts, including SRTP.
The last two count hardware submissions and completions. A request can span
multiple submissions. Hardware random number reads also increment both
hardware counters, so those increments alone cannot establish AES activity.

Check that `eip130_poisoned` stays zero and that errors, timeouts and
recoveries do not increase. The single-connection check still reports
`kernel-only` when only device-wide activity is available.

## NanoKVM SG2002

At boot, `modules-load.d` loads `onekvm_crypto_offload`. Its `modprobe.d`
soft dependency loads `onekvm_sg2002_ghash_opt` and `cvitek_spacc` first.
Check for `ctr(onekvm)` before the first connection. The kernel instantiates
GCM on demand.

If two sets of modules share names and a kernel release during testing,
rebuilding dependency indexes during boot can change which files load on
the next boot. A one-time `depmod -C` search order applies only to the
indexes it generates. After each reboot, check for `ctr-sg2002-tls` in
`/proc/crypto` and the `ktls_dma_calls` counter below. If only
`/proc/net/tls_stat` is present, check the loaded modules. `modinfo -n`
shows the file selected by the current index. To identify the running
version, compare the build ID in each of the three modules' live notes at
`/sys/module/<module>/notes/.note.gnu.build-id` with `readelf -n` on the
corresponding build artifact. If they differ, install the matching kernel
and modules through the board's update process, reboot and verify a new
connection.

For AES-GCM transmission, Linux 6.18 first tries `gcm(onekvm)`. The expected
combination is `gcm_base(ctr-sg2002-tls,ghash-sg2002-cryptodma)`. Records
retain independent authentication. The sender aligns the ciphertext start
after page refill, leaving at most 15 bytes of unused page space per record.
The wire length stays unchanged. The driver fills complete counters in
runs ending at low-byte carry boundaries and propagates carries through
the high bytes. CryptoDMA encrypts these counters while
the CPU gathers plaintext into separate storage. The C906 computes GHASH.
New connections use normal kernel `gcm(aes)` selection if the board provider
is unavailable.

When ChaCha20-Poly1305 is negotiated on an SG2002 kernel built without
`CONFIG_CRYPTO_CHACHA20POLY1305`, TX checks only registered AEAD
implementations to avoid loading missing modules on every connection.
`CONFIG_CRYPTO_LIB_CHACHA20POLY1305` alone does not register the AEAD.
If no implementation matches, OpenSSL sends in userspace with the
negotiated suite. Kernels built with the AEAD template retain normal
module loading.

For concurrent H.265, keep separate DMA inputs and outputs, complete counters
and the validated engine parameters. Use
`coherent_buffers=1 cached_data=1 ctr_explicit_counters=1 read_burst=16
write_burst=6 poll_interval_us=1` and `ctr_chain=0 rtos_ghash=0`.
Never use physical in-place DMA or native CTR.

The SG2002 GHASH implementation uses data-dependent table lookups and
does not guarantee constant-time execution. Check the selected provider
if your deployment requires constant time. `ONEKVM_KTLS_TX=off` keeps new
Core connections in userspace TLS. Other services can still use the driver.

### Run the optional self-test

After a kernel or driver change, build the [test module](../../meta-sipeed/meta-nanokvm/recipes-benchmark/sg2002-ktls-selftest/sg2002-ktls-selftest_1.0.bb)
separately on the build host. Normal images omit the module.

```sh
ONEKVM_DEBUG_WORKTREES=linux-sg2002-cryptodma \
  make ONEKVM_MACHINE=onekvm-nanokvm build package sg2002-ktls-selftest
```

On an idle test board, confirm that the matching kernel is running and
the drivers above are loaded. Copy `sg2002_ktls_selftest.ko` from the
package to `/run` on the board and run these commands as root.

```sh
insmod /run/sg2002_ktls_selftest.ko && rmmod sg2002_ktls_selftest
dmesg | grep sg2002_ktls_selftest | tail -n 3
```

After a successful load the last three test messages should confirm
GHASH and clone checks, CTR round trips, and the GCM known answer and
invalid tag rejection. Missing board providers fail the test. The test
increments engine counters and cannot establish whether HTTPS uses kTLS.
Read a new baseline before timing a transfer.

### Inspect the running system

```sh
cat /proc/net/tls_stat
grep -A 2 -E '^name[[:space:]]*:[[:space:]]*(ctr|gcm)\(onekvm\)' /proc/crypto
cat /sys/module/onekvm_crypto_offload/parameters/ktls_dma_min
for f in /sys/class/misc/onekvm-crypto-offload/ktls_* \
         /sys/module/cvitek_spacc/parameters/dma_jobs \
         /sys/module/cvitek_spacc/parameters/dma_timeouts \
         /sys/module/cvitek_spacc/parameters/ctr_inplace
do
    printf '%s ' "${f##*/}"
    cat "$f"
done
```

Take two samples with no other load. A bulk AES-GCM transfer should
increase `ktls_dma_calls` and `dma_jobs`. Software calls during key setup
and for small records contribute to `ktls_sw_calls`. Expect zero change in
`ktls_errors`, `dma_timeouts` and `ctr_inplace`. Other applications can use
the same engine. Check `TlsTxRekeyOk` and `TlsTxRekeyError` during key
updates. `ktls_dma_min` defaults to 65 CTR bytes including the 16-byte
GCM tag mask. For unpadded application records, DMA starts at 49 bytes in
TLS 1.2 and 48 bytes in TLS 1.3 due to the extra content type byte.
Requests below the threshold, over 32 KiB or in a context
that cannot sleep use synchronous software CTR before submission. The
driver propagates hardware errors without retrying encryption in place.

### Match the counters to the transfer

SPACC increments `dma_jobs` before starting DMA. The private CTR driver
increments `ktls_dma_calls` after the operation succeeds. The two files do
not share an atomic snapshot. Even two identical reads of each file can
include an operation in flight. For an exact comparison, isolate other
engine users and wait for stable counters before the first request and
after the last one completes. Then compare the deltas.

To measure the payload alone, take the baseline after the handshake and
warm-up on the same connection. Take the final reading after the receiver
confirms delivery and before closing the connection. Whole-connection
counts also include control records such as session tickets and the close
alert. Ticket counts depend on configuration and session resumption.

When testing batching, record application write sizes, TLS record counts
and DMA deltas. Combine fragments of the same frame that are already
available before writing to OpenSSL. TCP aggregation cannot merge TLS
records that have already been created. Send live video frames promptly.
