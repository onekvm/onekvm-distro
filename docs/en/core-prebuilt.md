# Prebuilt Core packages

English | [简体中文](../zh/core-prebuilt.md)

`onekvm-core` has two recipes with the same name and version, selected based on
whether the private layer is present in the workspace:

| Workspace | Active recipe | Core source |
| --- | --- | --- |
| `meta-onekvm-private` and `onekvm-core` present | Source recipe in the private layer (layer priority 12) | Compiles `onekvm-core` from source, as before |
| No private layer | Prebuilt recipe in `meta-onekvm` | Downloads the archive matching architecture, ABI, and Core version from `onekvm/onekvm-core-binaries` Releases |

When `scripts/kas.sh` finds `meta-onekvm-private/conf/layer.conf`, it adds the
layer to `BBLAYERS`; setting `ONEKVM_DISABLE_PRIVATE_LAYER=1` temporarily switches
to the prebuilt recipe. Both recipes produce the same packages (`onekvm-core`,
`onekvm-cli`, `onekvm-crypto-diag`) with identical package names, versions, and
dependencies, and `make build package onekvm-core` works the same way.
`ONEKVM_DEBUG_WORKTREES=onekvm-core`, `make dev repo create RECIPE=onekvm-core`,
and PGO variables apply only to the source recipe.

Unit files, packaging rules, and the pinned Core revision `ONEKVM_CORE_SRCREV`
live in `onekvm-core-common.inc` in the public layer. Changes limited to units or
packaging can reuse existing archives. After changing `ONEKVM_CORE_SRCREV`,
register matching new archives and checksums for supported machines; otherwise the
prebuilt recipe skips `onekvm-core`.

Preview releases provide four archives: RISC-V C906 musl (NanoKVM Cube / PCIe),
ARM64 Cortex-A53 musl (NanoKVM Pro / Go), ARMv7 Cortex-A7 musleabihf (PicoKVM),
and x86-64-v3 musl (QEMU). Builds install the corresponding system configuration
per machine.
[Core Releases](https://github.com/onekvm/onekvm-core-binaries/releases)

## Packaging preview releases

```sh
make ONEKVM_MACHINE=<machine> build core-release
```

Before the formal release, GitHub Releases and upload directories use
`onekvm-0.2.0-preview-<UTC-timestamp>`. Release archives and their top-level
directories use `onekvm-core-0.2.0-<arch-and-ABI>`, such as
`onekvm-core-0.2.0-aarch64-cortexa53-musl.tar.xz`. By default, the release tag
uses the UTC timestamp when the packaging command starts, formatted as
`YYYYMMDDTHHMMSSZ`. Use the same `ONEKVM_CORE_PREVIEW_TIMESTAMP` across machines
in the same release round:

```sh
timestamp=$(date -u +%Y%m%dT%H%M%SZ)
make ONEKVM_MACHINE=onekvm-nanokvm ONEKVM_CORE_PREVIEW_TIMESTAMP="$timestamp" build core-release
make ONEKVM_MACHINE=onekvm-nanokvm-pro ONEKVM_CORE_PREVIEW_TIMESTAMP="$timestamp" build core-release
make ONEKVM_MACHINE=onekvm-picokvm ONEKVM_CORE_PREVIEW_TIMESTAMP="$timestamp" build core-release
make ONEKVM_MACHINE=onekvm-qemux86-64 ONEKVM_CORE_PREVIEW_TIMESTAMP="$timestamp" build core-release
```

1. In the private layer, run `onekvm-core:do_core_release` to write the packaged
   executables, `features`, `THIRD-PARTY-NOTICES.txt`, and `manifest.json` into
   the build archive. The manifest records the full Core commit hash.
2. Upload assets and `.sha256` files are written under
   `<build-dir>/tmp/deploy/onekvm-core-release/<release-tag>/`. The release
   directory, manifest, and third-party license header are named by architecture,
   CPU tune, and ABI. Executables and license texts are preserved byte-for-byte,
   and the release archive is also copied into `DL_DIR` for local verification.
3. `onekvm-core-binaries.inc` records the tag and SHA-256 for each archive. The
   table keeps entries only for the currently pinned Core version.
4. Machines with identical ABI, CPU tune, and binary link dependencies that pass
   runtime checks can share the same archive. Set `ONEKVM_CORE_BIN_PREVIEW_ASSET`
   to the release asset name, `ONEKVM_CORE_BIN_PREVIEW_ROOT` to the archive's
   top-level directory, and pin all sharing machines to the same checksum.
5. Upload the `.tar.xz` archives and checksum files to the corresponding tag's
   GitHub pre-release in `onekvm/onekvm-core-binaries`, then commit the `.inc`
   file.

PGO `generate` builds and builds with `crypto-diag` cannot be published. PGO
profiles are maintained per machine. Executables are placed in the prebuilt
package with the exact bytes produced by the source build's packaging step; the
prebuilt recipe does not strip them again.

`features` is derived from the source build's packaging output and corresponds to
`onekvm_core_has` checks in the source recipe:

| Feature | Marker in packaging output |
| --- | --- |
| `network-policy-v1` | `${datadir}/onekvm/network-policy-v1` |
| `firewall-needed` | `onekvm-firewall.service.d/50-onekvm-firewall-needed.conf` |

When adding an install step that depends on a Core capability, update
`onekvm-core-common.inc`, `onekvm_core_has` in the source recipe, and the marker
table in the release task together.

## Verifying the prebuilt recipe

```sh
ONEKVM_DISABLE_PRIVATE_LAYER=1 make ONEKVM_MACHINE=<machine> build package onekvm-core
```

If the archive is already in `DL_DIR`, nothing is downloaded. Both recipes produce
the same IPK filename; run the build again without the variable afterward to
restore the source-built IPK in the deploy directory. Toggling the private layer
changes `BBLAYERS`, so BitBake re-parses all recipes.
