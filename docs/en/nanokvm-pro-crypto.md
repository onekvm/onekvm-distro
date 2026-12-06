# NanoKVM Pro Hardware Cryptography

English | [简体中文](../zh/nanokvm-pro-crypto.md)

The AX630C includes a dedicated EIP-130 cryptographic engine; the CPU itself
lacks ARM AES/SHA instruction extensions. These are distinct capabilities. The
AX630C's Cortex-A53 r0p4 reports only FP, ASIMD, CRC32, and CPUID, and OneKVM
OpenSSL reports `OPENSSL_armcap=0x1`, so cryptography cannot be accelerated by
forcing CPU instruction flags.

## Vendor interface

Vendor Linux 4.19 exposes `axcipher-*` and `/dev/ax_cipher`, which serve as a
porting reference. OneKVM uses the native ioctl interface described below and
does not depend on vendor glibc libraries or physical-address interfaces. The
driver does not automatically accelerate OpenSSL/TLS.

## Reusable source and interface gaps

The vendor implementation is not binary-only. Pinned SDK sub-repositories
provide reference source:

- [Linux 4.19 driver](https://github.com/onekvm/ax620e_sdk_kernel/tree/fd3114bfd3f984b5570fa8a5a564f1770cb8f751/linux/linux-4.19.125/drivers/crypto/axera):
  EIP-130 firmware, mailbox, IRQ, Crypto API, and misc ioctl.
- [MSP sample](https://github.com/sipeed/maix_ax620e_sdk_msp/tree/71ca5afe0b7db721c1c95a7488db6d9223060365/sample/cipher):
  API examples and userspace tests.
- `boot/uboot/u-boot-2020.04/cmd/axera/cipher/` in the SDK: bare-metal interface
  and test vectors.

The Linux driver matches `axera,cipher` with registers at `0x04900000`. It
provides an asynchronous request queue whose mailbox wait queue is woken by IRQ
rather than spinning in the caller. The original implementation also pokes
peripheral clock and reset registers directly; porting must integrate with the
current devicetree clock and reset frameworks.

The existing Crypto API driver registers AES ECB/CBC/CTR/ICM, DES/3DES,
SHA/HMAC, RSA, and RNG, but does not register `gcm(aes)` AEAD. The presence of
GCM/CCM enums in API headers does not prove that full AAD handling, tag
generation, and verification work. The CTR implementation also requires
16-byte-aligned input, so it cannot be applied directly to arbitrary-length
network packets.

OneKVM Core's `onekvm-webrtc` selects `Srtp_Aead_Aes_128_Gcm` by default,
implemented in
`rust/third_party/webrtc-srtp/src/cipher/cipher_aead_aes_gcm.rs` in the Core
repository. Porting only an ECB/CTR driver or enabling OpenSSL alone therefore
does not accelerate current SRTP traffic.

## Linux 6.18 driver and application ABI

`linux-6.18-ax620e/drivers/crypto/axera/axera-eip130.c` uses the current Crypto
API, `crypto_engine`, CCF/reset, DMA, and IRQ to provide `axera-eip130-ecb`,
`axera-eip130-cbc`, and `axera-eip130-ctr`. AES supports 128/192/256-bit keys;
CTR supports arbitrary lengths, unaligned scatterlists, and full 128-bit counter
carry. The devicetree uses `axera,ax630c-eip130`, managing clocks and resets
through kernel frameworks instead of overwriting peripheral register blocks.
Firmware is installed by the pinned `axera-eip130-firmware` package.

Applications call synchronous ioctls on `/dev/axera-eip130` (root-only, `0600`);
neither the production plugin nor diagnostics use `AF_ALG`. The UAPI is uniquely
defined in `include/uapi/linux/axera_eip130.h`: fixed-layout ABI 1 exposes
one-shot `SET_KEY` and `RUN`, accepting only process virtual addresses and never
physical addresses or raw tokens. Each fd manages its own key, buffers, and
requests, wipes secret material on close, and cleans buffers after each run.
Internally it selects the Crypto API transform by exact hardware driver name and
forbids software AES fallback.

Upward, `ax630c.so` still exports the generic OneKVM Crypto Backend ABI v1. For
GCM, it batches multiple packets' J0/counter blocks into a single hardware ECB
submission; OpenSSL's GCM construction consumes the resulting hardware keystream
and computes GHASH/XOR. This is partial hardware offload, not full hardware GCM.
Single and batched GCM, CTR, arbitrary lengths, AAD, and in-place encryption are
supported, up to 64 KiB per item and 32 items per batch. Typical 8×1200-byte
packets share a single hardware submission; batches exceeding staging capacity
are split into chunks. See the
[Pro offload ABI](https://github.com/onekvm/onekvm-video-ax630c/blob/master/docs/zh/crypto-offload.md)
for full details.

Fixed implementation overheads include redundant memory barriers on every token
MMIO word, reading all response words in the IRQ handler, and per-packet
syscalls/queuing/IRQs inside a batch. The driver now uses relaxed MMIO payload
writes with an ordered doorbell, reads only AES status/sequence in the IRQ, and
merges syscalls and hardware requests for true batching. Shutdown stops
accepting requests, drains the queue, and then resets and gates clocks under
mutual exclusion with worker/recovery paths.

After a 100 ms timeout, the driver masks and synchronizes the IRQ, resets the
engine including the AXI master, keeps the device poisoned, and does not copy
failed output back to userspace. Writing `1` to the platform device's `recover`
attribute as root reinitializes the engine under the worker mutex; if recovery
fails, the engine stays isolated. The Pro plugin requests recovery after `EIO`
or `ETIMEDOUT` while still returning the error for the original request;
existing fds and keys remain usable after successful recovery. `stats` reports
request, byte, error, timeout, poisoned, submit/complete, spurious IRQ, and
recovery counters. Pro builds the hwrng core in (`CONFIG_HW_RANDOM=y`), and the
driver configures TRNG once firmware is ready and registers hwrng
`axera-eip130`, providing `/dev/hwrng` so the kernel random pool periodically
draws hardware entropy. TRNG shares the mailbox, mutex, and output buffer with
AES; if firmware rejects TRNG configuration, the driver only logs a warning and
AES remains usable. Reads from `/dev/hwrng` fail while poisoned, and the first
read after `recover` reconfigures TRNG. Because the module loads only after
initial crng readiness, it does not shorten initial seeding time. DES, hash, and
RSA Crypto API algorithms are not ported.

Core selects hardware SRTP TX—including small packets—once the descriptor
declares `srtp-tx-offload`. Hardware errors, short outputs, and session creation
failures all return errors with no software fallback. A failed batch is dropped
entirely, and subsequent transmits pause during a 1–30 second backoff before
retrying hardware. Startup probe failure still keeps the hardware selection,
while load or ABI errors fail service startup explicitly. Software benchmarking
uses an explicit test mode rather than a failure fallback.

## Verification

`onekvm-crypto-diag` provides `onekvm-crypto-bench`. The software path uses the
same Rust `aes-gcm` crate as SRTP, and the hardware path uses the actual plugin;
ciphertexts and tags are verified outside the timed loop. Tests must cover all
three key lengths, empty messages, unaligned buffers, AAD, in-place processing,
counter carry, mixed batches, concurrency, and timeout recovery.

Pin the CPU governor and frequency, and alternate fixed-bitrate and saturation
throughput measurements. Normalize whole-system CPU from `/proc/stat` across all
CPU time so worker threads, IRQs, and background services are included;
per-process CPU cannot substitute for this metric. Syscall overhead on small
packets can exceed the software path, so never compare CPU percentages taken at
different throughputs. Live-stream verification must check authentication, RTP
sequence numbers, decode errors, and post-fault recovery. Receive buffers must
hold at least a 1472-byte UDP payload to avoid truncating valid packets.

Validate `hwrng` with FIPS 140-2 20,000-bit block tests (the same four tests as
`rngtest`) against equal-length reads from `/dev/urandom`, while also testing
concurrency with AES requests, recovery after injected timeouts, and module
unload during active reads.
