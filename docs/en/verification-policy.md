# Release verification algorithms

English | [简体中文](../zh/verification-policy.md)

Distro signing configuration is centralized in
`meta-onekvm/conf/distro/include/onekvm-verification.inc`. Package indexes,
system updates, offline extension bundles, and install images all use ECDSA
P-256 + SHA-256; each entry point verifies its artifacts as listed below.

| Artifact | Digest | Authentication | Implementation |
| --- | --- | --- | --- |
| Published feed `Packages` / `Packages.asc` | SHA-256 | ECDSA P-256, detached OpenPGP signature | `scripts/publish-feed.sh`, GnuPG, opkg |
| IPKs in index | `SHA256sum` | Signed index binds filename, length, and digest | opkg |
| System update `.fwup` | SHA-256 | ECDSA P-256, CMS; payload verified via dm-verity | RAUC |
| Offline extension bundle `.ipks` v2 | SHA-256 | Detached OpenPGP signature binds raw manifest bytes; manifest binds root package, full IPK filename set, and per-file digests | Extension host web precheck, install task, CLI offline install, and system-update supplemental packages |
| Install image `.img`, `.img.gz`, `.img.xz` | SHA-256 | Trailing ECDSA signature binds decompressed length, content digest, and target machine | Installer and Recovery verify before writing; post-write verification follows each storage layout |

Published indexes omit `MD5Sum`. OE internal indexes and installed IPK file
records may retain MD5 compatibility fields; on-device opkg prefers SHA-256 when
downloading packages. Upstream opkg's CMake does not emit `WITH_SHA256` into
`config.h`, so enabling PACKAGECONFIG alone is insufficient;
`meta-onekvm/recipes-devtools/opkg/files/0002-cmake-export-sha256-option.patch`
adds the macro, otherwise SHA-256-only indexes are rejected or fall back to MD5.
This policy does not cover TLS, SSH, or source-download checksum formats.

## Trust stores

| Artifact | On-device trust store | Source |
| --- | --- | --- |
| Package feeds and offline extension bundles | `/etc/opkg/gpg/pubring.kbx` | `onekvm-feed-key` |
| System updates | `ca.cert.pem`, path set by `[keyring]` in each machine's RAUC `system.conf` | `rauc-conf` |
| Install images (Recovery) | `/etc/onekvm-recovery/image-publishers.pem` in initramfs | `onekvm-recovery` |
| Install images (Installer) | `/etc/onekvm/image-publishers.pem` or release built-in certificates | Installer |

- Public keys for online custom feeds apply only to that feed and cannot
  authorize offline extension bundles.
- Offline uploads reject unsigned v1 archives and standalone extension IPKs by
  default. On development devices, root can create
  `/run/onekvm/allow-unsigned-extension-packages` with mode `0600` to
  temporarily allow both inputs; deleting the file or rebooting revokes it. v2
  still requires signature verification, and kernel-related IPKs must still
  match the target kernel's release and magic.
- After updating public keys, the extension host rebuilds
  `/run/onekvm/opkg-gpg` before refreshing feeds; sync that directory before
  invoking opkg manually as well.
- For development or offline acceptance testing, set
  `ONEKVM_IMAGE_TRUST=/path/publishers.pem` for the Installer process; results
  apply only to that trust store. Install-time signature verification protects
  only the artifact at the write entry point; see [Boot trust](boot-trust.md)
  for firmware, power-on boot, and the mounted root filesystem.

Install images are signed and staged with `make build image stage` and verified
before upload with `make build image publish`; see
[Install image publisher verification](install-image-signing.md) for parameters.

## Keys

`scripts/prepare-verification-keys.sh` prepares development keys under the
Make-selected machine's state directory: `signing/gnupg-p256/` (OpenPGP P-256)
and `signing/rauc/development-p256.{key,cert}.pem`. The build container mounts
this directory at `/work/signing`, and `scripts/publish-feed.sh` uses the same
directory by default to avoid mismatch between built trust stores and publish
signatures; `SIGNING_DIR` / `GPG_HOME` can explicitly specify release keys.
Repeated builds reuse existing keys and do not rotate them automatically.
Development keys are not committed to Git, and official release private keys
must be managed separately.

The script does not overwrite legacy `signing/gnupg/` or
`signing/rauc/development.cert.pem`. If legacy keys exist, their public keys are
also included in the on-device trust stores so legacy signatures remain valid
during migration; revoking legacy trust anchors must be scheduled separately.
Devices trusting only legacy keys must first install the new opkg/libopkg,
`onekvm-feed-key`, and `rauc-conf` via an existing trusted channel before
switching to P-256-signed feeds, otherwise updates are rejected. Verify actual
publishing key fingerprints against on-device trust stores before making a feed
public; machines do not need to share private keys.

## SHA-256 in Recovery

C906 supports only XTheadVector 0.7.1 and cannot execute RVV 1.0 or Zvknha. On
C906, Recovery uses `th.*` vector instructions to compute the message schedule
for four consecutive 64-byte blocks in parallel; other architectures use the
scalar path, and `ONEKVM_SHA256_SCALAR=1` forces scalar execution for
comparison. GnuPG, opkg, OpenSSL, Rust, and Go implementations are unaffected.
P-256 is a unified policy choice; verification speed is not faster than the
previous Ed25519 or RSA.

## Regression checks on changes

- Package feeds: trusted feeds update and download normally; tampered indexes or
  IPKs, missing signatures, and unknown public keys are all rejected.
- System updates: RAUC accepts valid `.fwup` bundles and rejects artifacts with
  modified CMS signatures.
- Offline extensions: trusted signatures pass; tampered payloads, missing
  signatures, invalid signatures, and bundles signed with an online custom
  feed's public key are all rejected.
- Install images: trusted images read back identically after writing to the
  inactive slot; wrongly signed, tampered, and unsigned images fail before
  writing.
- On-device results depend on the trust anchors actually installed at the time
  and must be recorded alongside the publishing keys.
