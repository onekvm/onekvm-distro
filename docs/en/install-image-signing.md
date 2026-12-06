# Install image publisher verification

English | [简体中文](../zh/install-image-signing.md)

## Building and publishing

First check the build directory with `make ONEKVM_MACHINE=<machine> config show`,
then generate the raw image with `make build image sd` or
`make build image emmc`. OE build outputs remain unchanged. Pass the deploy file
for the selected machine into signed staging or publishing, for example NanoKVM
SD:

```sh
make ONEKVM_MACHINE=onekvm-nanokvm build image stage \
  IMAGE_PROFILE=nanokvm IMAGE_FILE=/path/to/deploy/onekvm-nanokvm-0.2.0-r50.img \
  IMAGE_COMPRESSION=xz IMAGE_RELEASE_DIR=/path/to/staging \
  IMAGE_SIGNING_KEY=/path/to/signer.key.pem IMAGE_SIGNING_CERT=/path/to/signer.cert.pem
```

| Machine | Artifact profile | Image install entry points |
| --- | --- | --- |
| NanoKVM Cube / PCIe | `nanokvm` | Installer, Recovery inactive slot |
| NanoKVM Pro | `pro-sd`, `pro-emmc` | Installer, Recovery inactive slot |
| NanoKVM Go | `nanokvm-go-sd` | Host verification before writing media, Recovery serial install to inactive slot |
| PicoKVM | `picokvm-sd` | Host verification before writing media |

`IMAGE_COMPRESSION=raw` is the default; `gz` and `xz` are also supported.
Release XZ uses a 1 MiB dictionary. Each compression format is encoded after
signing, so decompression yields the signed `.img`. The `.sha256` checksum file
covers the full bytes of the uploaded artifact, while the signature is embedded
in the image. Different compressed artifacts can be staged separately from the
same raw build image. QEMU x86 release builds produce `.wic.qcow2`.

For official uploads, run `make build image publish` with the same parameters,
plus `IMAGE_PUBLISHER_TRUST=/path/to/image-publishers.cert.pem`,
`IMAGE_RELEASE_REPO=onekvm/onekvm-release-nanokvm`, and
`IMAGE_RELEASE_TAG=<existing-tag>`. The image and checksum file are uploaded
only when the signing key matches a public key in the trusted certificate store.
The upload command preserves existing artifacts with the same name. You can
upload to a draft first, verify that the official Installer and target Recovery
use the same public key, and then publish the release.

## Trust and compatibility

- Official Installer release builds embed public keys from the repository
  variable `IMAGE_PUBLISHER_CERTS_PEM`. Stable Recovery pins public keys from
  the machine build state directory `signing/rauc/image-publishers.cert.pem`
  into `/etc/onekvm-recovery/image-publishers.pem` in initramfs. Official
  private keys are held by the publisher and passed explicitly. Provide
  publisher certificates through an existing trusted channel during deployment.
- Local development reuses the machine's
  `signing/rauc/development-p256.{key,cert}.pem`. Preview Recovery accepts the
  development public key for the same machine. Self-managed Installer operations
  can explicitly set `ONEKVM_IMAGE_TRUST=/path/to/cert.pem` or configure
  `/etc/onekvm/image-publishers.pem`. Preparing an installation embeds the
  current trust configuration into the installer's recovery initramfs.
- Signatures travel with the image onto offline media. New Installers and
  Recoveries reject unsigned older releases; obtain signed releases from a
  trusted channel. Tasks previously prepared with Loader API 2 that have not yet
  been armed must be prepared again. Old Recoveries should first be upgraded via
  a trusted `.fwup` and booted from the upgraded slot. If the old slot can still
  be booted, verify whether the old slot's Recovery provides equivalent
  verification. Raw USB disk export is a manual disk-writing channel.
- For Go/PicoKVM, verify an already decompressed image on the host with
  `onekvm-recovery-image verify FILE PROFILE TRUST`, where `TRUST` is a PEM
  certificate store obtained separately from a trusted channel. The read-only
  Installer check command is
  `onekvm-installer verify --profile nanokvm --image FILE`.

## Format and writing

A 512-byte publisher sector is appended to the end of the raw image (including
any existing OneKVM structured trailer). The first 88 bytes form the signing
input: 16-byte `ONEKVM-IMG-SIG\0\0`, 8-byte raw image length (little-endian),
32-byte SHA-256 digest, and 32-byte zero-padded ASCII profile. This is followed
by a 2-byte little-endian signature length, the DER ECDSA P-256/SHA-256
signature, and zero padding. Verifiers pin the P-256 public key directly from
trusted certificates; no certificate is embedded in the image. Rotating public
keys relies on a trusted certificate update.

Installer checks the publisher and machine in a single decompression and staging
pass; recovery writes re-verify the RAM-resident copy against the certificate
configuration carried in at boot. Writing to disk excludes the metadata and
signature sector. Recovery holds the complete decoded artifact in private tmpfs,
verifies the signature, digest, and target, then marks and length-limits the
write to the inactive slot, reads back the root filesystem, and updates boot
files. Browser uploads use the same entry point. Recovery handles one
storage-modifying Web operation at a time. Size limits are calculated from the
decoded artifact and available memory; XZ decoding in Installer requires `xz`.
Normal Recovery requires at least 16 MiB of free filesystem headroom and
reserves at least an additional 32 MiB of `MemAvailable`.

For the boundary between install-artifact publisher verification and the
boot-time chain of trust, see [Boot trust](boot-trust.md).
