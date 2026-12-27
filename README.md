# onekvm-distro

English | [简体中文](README.zh-CN.md)

The OpenEmbedded distribution for OneKVM. It provides machine BSPs and the build
entry points for system images, kernels, applications and extensions. The system
uses systemd, musl and opkg. Images use a read-only SquashFS root, with `/data`
providing a writable root overlay. Machines with RAUC support update through
boot/rootfs A/B slots.

## Quick start

The host needs Linux, Git, GNU Make, Python 3, GnuPG, OpenSSL, `flock`, and Docker
or Podman. Podman is used automatically when the Docker daemon is unavailable;
`ONEKVM_CONTAINER_ENGINE=docker|podman` selects one explicitly. x86 QEMU/KVM
acceptance tests also need a writable `/dev/kvm`.

For NanoKVM Cube / PCIe, run from the repository root:

```sh
# 1. Initialize the host build environment and select the default machine
bash tools/setup_env.sh --machine onekvm-nanokvm

# 2. Build the default image (or specify a type, e.g. `make build image sd`)
make build image
```

`bash tools/setup_env.sh` checks required host tools and Docker/Podman, pulls
the pinned kas image, and saves the default machine (interactive when
`--machine` is omitted; pass `--check` to verify without changing anything).
All public component sources and prebuilt Core archives are fetched automatically
from GitHub at their pinned commits during the build. Run `make config show` at
any time to inspect the effective machine, configuration file, and build
directory. To use a specific configuration file for one run, pass
`make CONF=<file> ...` (for example `make CONF=build.go.conf build image`;
`make CONF= ...` disables `build.conf`).

### Build inputs

| Build scope | Inputs |
| --- | --- |
| Public system images and IPKs | Fetched automatically from GitHub using the pinned commits and component locks. Core uses the [prebuilt archive](docs/en/core-prebuilt.md) matching its pinned revision; covered machines are listed in `meta-onekvm/recipes-onekvm/onekvm-core/onekvm-core-binaries.inc`. |
| NanoKVM Pro / Go | The [AIC8800 wireless firmware](docs/en/nanokvm-pro-wireless.md#firmware-sources) is fetched during the build. |
| x86_64/QEMU system image | OpenEmbedded builds the simulated desktop from packages in the [QEMU layer](meta-qemu/meta-qemux86-64/README.md). |

### Dev Container

VS Code Dev Containers and the `devcontainer` CLI are supported on Linux Docker
hosts. Open the **`onekvm-distro` directory** by its real host path (not a
symlink) and run **Dev Containers: Reopen in Container**; with Remote SSH, connect
to the build host first.

The container includes Make, Python, signing tools and ARM QEMU, and uses the host
Docker to start the kas build container chosen by `scripts/kas.sh`. The parent
directory is mounted at its original host path, so `.env`, `.oe` and caches stay
on the host and survive container rebuilds. On start it only shows help; it does
not select a machine, clone sources or build.

```sh
devcontainer up --workspace-folder "$PWD"
devcontainer exec --workspace-folder "$PWD" make config show
```

- x86 KVM acceptance: add `"runArgs": ["--device=/dev/kvm"]` at the top level of
  your local `.devcontainer/devcontainer.json` and rebuild; `scripts/kas.sh` passes
  the device on to the kas container.
- If development repository mappings in `.env` or `KAS_WORK_DIR` point outside the
  parent directory, add a bind mount with identical host and container paths and
  rebuild.

## Commands

Commands are grouped by purpose. Run `make` for an overview, `make help build` or
`make build help` for the next level, and `make build image help` for image types.
Help never starts a build.

| Group | Common commands | Purpose |
| --- | --- | --- |
| `config` | `make config show`, `make config machine`, `make config kernel` | Show configuration, select a machine, configure the kernel |
| `build` | `make build kernel`, `make build firmware`, `make build image sd`, `make build package onekvm-ui`, `make build extension host` | Build kernels, firmware, images, applications and extensions |
| `dev` | `make dev shell`, `make dev repo create`, `make dev repo list`, `make dev repo reset` | Enter the build environment, manage development sources |
| `feed` | `make feed build`, `make feed stage`, `make feed publish`, `make feed serve` | Extension package feeds |
| `check` | `make check machine`, `make check parse`, `make check layers`, `make check all` | Recipe parsing and layer checks |
| `test` | `make test qemu`, `make test x86 smoke`, `make test x86 all` | QEMU smoke tests and x86 acceptance |
| `workspace` | `make workspace setup`, `make workspace usage`, `make workspace clean` | Prepare sources, show disk usage, clean outputs |

`make setup` is a shortcut for `make workspace setup`. Each invocation runs one
command; `build package` and `build extension` accept several names. A group on its own (such as `make build`) only shows help.

### Selecting a machine

The machine defaults to `machine` in `build.conf`, then `ONEKVM_MACHINE` in `.env`.
`make config machine` selects one interactively (a numbered list when dialog and
whiptail are missing) and writes it to `.env`; without a terminal, use
`make config machine MACHINE=onekvm-nanokvm`. To act on one machine,
pass it as a Make argument, not as `ONEKVM_MACHINE=... make ...` (`.env` would
override it):

```sh
make ONEKVM_MACHINE=onekvm-nanokvm-pro build image emmc
make ONEKVM_MACHINE=onekvm-nanokvm-pro build package onekvm-core onekvm-ui
make ONEKVM_MACHINE=onekvm-nanokvm build extension samba host
```

Persistent settings and debug branches go in `build.conf` (a local, uncommitted
file that takes precedence over `.env`): `[common]` applies to every machine and
`[<machine>]` overrides individual keys. Copy it from
[`build.conf.example`](build.conf.example); `make CONF=<file> ...` uses another
configuration for one run. Format and precedence are described in
[debug builds](docs/en/debug-build.md#build-configuration-file). `.env`, `build.conf` and `.oe/`
are local state; `.env.example` and `build.conf.example` provide starting formats.

### Machines and kas configuration

`mk/machines.mk` maps machines and image types to configurations in `kas/`;
`make config show` prints the `KAS_CONFIG`, `IMAGE_KAS` and `KAS_BUILD_DIR` in use.

| Machine | `ONEKVM_MACHINE` | Image types (default) | Firmware |
| --- | --- | --- | --- |
| NanoKVM Cube / PCIe | `onekvm-nanokvm` | `sd` (default), `nfs`, `bootstrap-plain`, `kernel-update` | `kas/nanokvm-firmware.yml` (FIP of FSBL, OpenSBI, U-Boot and cvirtos) |
| NanoKVM Pro | `onekvm-nanokvm-pro` | `sd` (default), `emmc`, `nfs` | `kas/nanokvm-pro-firmware.yml` |
| NanoKVM Go | `onekvm-nanokvm-go` | `sd` (default), `nfs` | `kas/nanokvm-go-firmware.yml` |
| PicoKVM | `onekvm-picokvm` | `sd` (default), `nfs` | `kas/picokvm-firmware.yml` |
| x86_64/QEMU | `onekvm-qemux86-64` | Default image (`onekvm-image` and its RAUC bundle) | — |

kas files are named `<machine>-<purpose>.yml` (for example `-kernel`, `-system`,
`-sd`, `-emmc`, `-nfs`, `-firmware`) and include each other in layers, all ending at
[`kas/base.yml`](kas/base.yml). `screen-display-*.yml` are fragments shared by
machines with a screen; `check-layer.yml` is the isolated environment for
`yocto-check-layer`. `-system` is a machine's default configuration for packages
and kernels, with the same layers as its images. Personal `externalsrc` paths, temporary revisions and device debugging
overrides must not be committed to `kas/`.

### Build behavior

- `make build image` builds the default image (same as `make build image default`).
- `make build package` and `make build extension` run `package_write_ipk` and then
  `do_rm_work` for their targets; externalsrc debug recipes keep their work
  directories. Neither builds an image. `build package` accepts the machine aliases
  `mmf` (NanoKVM) and `rk-mpp` (PicoKVM); `build extension` accepts a key from the
  component lock, `host` or a full PN, and lists the choices when given no name.
- `make build all` builds the machine's default image, the same as `make build image`.
- `make config kernel` configures the kernel in the OE environment and saves the
  difference from the baseline to `.oe/menuconfig/<machine>.cfg`.
- Every build runs through `scripts/kas.sh` in a pinned kas container; there is no
  out-of-tree build path.

Different machines can build at the same time. `ONEKVM_MACHINE` isolates the
`.oe/<machine>/` state; locks protect the machine state and `KAS_BUILD_DIR`
separately, so targets sharing a build directory still run one at a time. Downloads
and sstate are shared through `.oe/downloads` and `.oe/sstate-cache`:

```sh
make ONEKVM_MACHINE=onekvm-nanokvm build image sd &
make ONEKVM_MACHINE=onekvm-picokvm build image sd &
wait
```

Commands for the same machine wait for the default lock and reuse the selected
directory. Do not override build directories, caches or locks to skip the queue,
and do not start a separate kas container.

### Components and debug sources

The OE layers shipped inside component repositories are registered in
`kas/components.lock` (needed by images) and `kas/components-extensions.lock`
(optional extensions), with their repository, pinned commit, layer path and recipe
PNs. `scripts/kas.sh` generates the kas configuration for the needed components in
`.oe/<machine>/onekvm-components.yml` on every run. See
[component recipes](docs/en/component-owned-oe-recipes.md) for the format and
responsibilities.

Debug sources need no commit and do not change a recipe's `PR`/`SRCREV`:

```sh
ONEKVM_DEBUG_WORKTREES=onekvm-ui make build package onekvm-ui
ONEKVM_DEBUG_WORKTREES=onekvm-extension-rustdesk make build extension rustdesk
ONEKVM_DEBUG_WORKTREES=linux-6.18-sg200x make ONEKVM_MACHINE=onekvm-nanokvm build kernel
```

A change in content produces a new `.debug<UTC time>` revision; without selected
debug sources the pinned revision is used strictly. `make dev repo create` checks out
a long-lived development repository from a recipe. To verify component commits
that are not pushed yet, set `ONEKVM_COMPONENT_LOCAL_MIRROR=1`; release builds must
not set it. The full workflow, deployment limits and cache behavior are in
[debug builds](docs/en/debug-build.md).

### Package architectures

- Userspace IPKs are named by "runtime architecture + CPU type", such as
  `aarch64_cortex-a53`; machine packages and kernel ABI dependencies stay separate.
  See [package architectures](docs/en/package-architectures.md).
- The kas container and every upstream layer commit are pinned. Downloads, sstate,
  build outputs, test evidence and release archives live in `.oe/` and are not
  tracked by Git.

## Package feeds

Both release channels use `https://pkg.onekvm.org` with separated CPU-architecture
and machine-target feeds: `ONEKVM_RELEASE_CHANNEL=preview` (default) uses
`/preview/<version>/{packages,targets}/...`, and `stable` uses
`/<version>/{packages,targets}/...`. Shared packages live under `packages/all` and
`packages/<arch>/{main,extensions}`; machine-specific packages live under
`targets/<product>`.

```sh
make ONEKVM_RELEASE_CHANNEL=stable feed build
make ONEKVM_RELEASE_CHANNEL=stable feed stage
FEED_DEST=<target directory or rsync address> make feed publish
```

- `feed build` builds the full runtime dependencies of
  `packagegroup-onekvm-feed-tools` (optional network and diagnostic packages, the
  CLI); build other optional extensions separately with `make build extension <id>`.
- `feed stage` merges the existing staged feed with the IPKs in the current deploy
  directory into `.oe/feeds/<channel>/<product>/<version>/`, keeping optional
  packages that were not rebuilt.
- `feed publish` runs `feed build`, `feed stage` and the upload to `FEED_DEST`.
  `FEED_BASE_URL` overrides the public feed address.
- Staging and publishing for the same product and system version refuse to remove
  existing packages or lower index versions; publishing reads the target feed index
  first to check.
- System components (Core, CLI, UI, extension host, video backends, machine and
  screen configuration, persistence, watchdog, boot recovery and similar) are only
  updated with the signed system image and never enter the extension feed;
  `scripts/feed_policy.py` filters them and the publish check rejects them. The
  extension installer checks dependencies against the image's opkg baseline and
  refuses to replace system components in the image.

## Layer layout

| Path | Contents |
| --- | --- |
| `meta-onekvm` | Distribution policy, common images, services, applications and shared classes |
| `meta-onekvm-bsp` | BSP policy shared across vendors: low memory, screens, kernel module packaging, the upstream U-Boot base recipe |
| `meta-sipeed` | Recipes shared by Sipeed machines, such as `linux-ax620e` and the AX620E U-Boot patches for NanoKVM Pro and Go |
| `meta-sipeed/meta-nanokvm` | NanoKVM Cube / PCIe (SG2002) |
| `meta-sipeed/meta-nanokvm-pro` | NanoKVM Pro (AX630C) |
| `meta-sipeed/meta-nanokvm-go` | NanoKVM Go (AX620Q) |
| `meta-luckfox/meta-picokvm` | PicoKVM (RV1106) |
| `meta-qemu/meta-qemux86-64` | x86_64 QEMU acceptance machine |

[`kas/base.yml`](kas/base.yml) loads the distribution and common BSP layers; each
machine's kas configuration then adds the vendor and machine layers. Shared machine
policy lives in
[`meta-onekvm-bsp/conf/machine/include/`](meta-onekvm-bsp/conf/machine/include/).
Image, boot, update bundle and kernel recipes live in `recipes-core/images/`,
`recipes-bsp/boot/`, `recipes-core/bundles/` and `recipes-kernel/linux/`. A
`.bbappend` sits in the same category directory as its recipe, and machine-specific
appends go in the machine layer. `recipes-onekvm/` holds OneKVM's own recipes and
their appends. Patch rules are in [patch ownership](docs/en/oe-patch-ownership.md).

## Tests and checks

### x86 acceptance

| Command | Contents |
| --- | --- |
| `make test x86 smoke` | Quick regression: 3 cold boots and one signed A/B update with automatic rollback |
| `make test x86 runtime` | Cold boots, A/B, signatures and access control, storage faults, power-loss recovery, repeated A/B cycles |
| `make test x86 video` | Install, enable, probe and remove VNC, RustDesk, RTSP, RDP and Sunshine in a disposable guest. Check one and two streams each for RustDesk and RTSP, then run both protocols together. |
| `make test x86 build-paths` | sstate, clean and offline rebuilds, comparing SquashFS, kernel and initramfs contents |
| `make test x86 evidence` | Archives release artifacts and test evidence in `.oe/release/<id>/` with one `SHA256SUMS` |
| `make test x86 all` | Builds the image, then runs `build-paths`, `runtime` and `evidence` |

The video test needs the x86 image and local IPKs. Build the packages together
after building the image.

```sh
make CONF= ONEKVM_MACHINE=onekvm-qemux86-64 build image
make CONF= ONEKVM_MACHINE=onekvm-qemux86-64 build package \
    onekvm-extension-vnc onekvm-extension-rustdesk onekvm-extension-rtsp \
    onekvm-extension-rdp onekvm-extension-sunshine onekvm-freerdp uriparser json-c
make CONF= ONEKVM_MACHINE=onekvm-qemux86-64 test x86 video
```

The guest installs local extensions through the extension host. Only RDP
0.1.2-r0 and 0.1.3-r0 packages that explicitly depend on system FreeRDP use
opkg. The summary identifies these runs. The guest allows two RustDesk clients
with a temporary password.
Both connect over separate loopback connections. The test checks H.264 picture
boundaries and timestamps from an IDR onward. When the second viewer disconnects,
the first must keep receiving pictures on its original connection.
VNC completes RFB initialization and checks framebuffer geometry and pixel
depth. RDP negotiates NLA. Sunshine handles a Moonlight challenge without
`phrase`. The simulated video backend provides H.264 only. The test sets the
RTSP preference to H.265 and requires the server to advertise and deliver
H.264. Each viewer must start at an IDR. An RTSP picture must keep the same
timestamp across all its slices. After each removal the test checks systemd
for failed video services. It also checks the guest console for process
crashes after each removal and at shutdown.

With FFmpeg on the build host, the same command decodes the five recordings
through the last complete picture on each connection. This covers playback
before, during and after a second viewer connects. Each recording must
decode without errors, with one picture per complete video access unit and
at least five pictures. Distinct timestamps measure progress independently
because RustDesk timestamps have millisecond precision. The summary reports
transport timestamps and decoded frames separately. Without FFmpeg, the
summary marks decoding as skipped.
Check MJPEG and actual client display on hardware.

Adjust counts with `OE_X86_BOOT_RUNS` (default 20), `OE_X86_SMOKE_BOOT_RUNS`
(default 3) and `OE_X86_AB_CYCLES` (default 20); `make help test x86` lists every
subcommand. To boot a read-only snapshot by hand:

```sh
make ONEKVM_MACHINE=onekvm-qemux86-64 dev shell
# then, inside the kas shell:
runqemu onekvm-image nographic slirp snapshot kvm
```

`make test qemu` runs a QEMU smoke boot for the current machine; PicoKVM is
currently supported. Network extension join, upgrade and reboot regressions are
described in [extension CI](docs/en/extension-ci.md).

### OE metadata checks

Choose by the scope of the change; a normal build parses the same configuration, so
no extra parse is needed.

| Change | Check |
| --- | --- |
| Docs, host command dispatch | Host unit tests, without starting OE |
| Application or extension source | Build the needed packages, without a full parse or world signatures |
| One machine's recipes or configuration | `make ONEKVM_MACHINE=<machine> check machine` |
| Shared metadata affecting both x86 and NanoKVM | `make check parse`, or check only the affected machines |
| Layer registration, dependencies or compatibility | `make check layers`, optionally limited to `distro` / `bsp` |

`yocto-check-layer` runs in a separate build directory created by
`kas/check-layer.yml`; the layer under test must not already be in `BBLAYERS`.

### Host unit tests

`scripts/tests/` contains Python `unittest` tests for command dispatch, `build.conf`
parsing, kas state, feed policy and some recipe scripts. They do not start OE and
have no Make entry point:

```sh
python3 -m unittest discover -s scripts/tests                        # all
python3 -m unittest discover -s scripts/tests -p test_build_config.py  # one file
```

Tests that depend on build outputs are skipped when those outputs are missing.

### CI

| Workflow | Trigger | Contents |
| --- | --- | --- |
| `public-build.yml` (Public OE package build) | Pull requests, pushes to `main`/`master`, manual | Prepares NanoKVM sources from public repositories only and builds the Core, CLI, UI and language pack IPKs; artifacts are attached to the run |
| `oe-x86.yml` (OE x86_64 acceptance) | Manual or `oe-x86-*` tags, only in `onekvm/onekvm-distro` | Runs `make test x86 all`, then builds the video packages and runs `make test x86 video` on a self-hosted runner |

Select `video_only` when starting the workflow manually to build the image and
run just the video checks. This mode skips the release evidence upload.
Both modes test the five video extension commits in `kas/components-extensions.lock`.
After a successful run, download `onekvm-oe-x86-video-<run_id>-<attempt>` from
the run's Artifacts for the test summary, IPK checksums and picture count for
each recording. This artifact excludes recordings and the guest console log.

For a local run with a candidate plugin, set `ONEKVM_DEBUG_WORKTREES` to its
repository name when building the packages, for example
`ONEKVM_DEBUG_WORKTREES=onekvm-extension-rtsp`.

The x86 workflow runner needs Docker or Podman, at least 80 GiB of free space and a
writable `/dev/kvm`, and carries the label `onekvm-oe-x86`. Install FFmpeg on the
runner host to check decoded H.264 pictures. Without it the workflow checks
protocols and stream delivery and marks decoding as skipped. The repository variable
`ONEKVM_CI_WORKSPACE` points to the source workspace on the runner, which must
contain the private layer, the sibling Git repositories used by recipes, the commits
pinned in `kas/components.lock` and the QEMU desktop rootfs. The x86 local mirror
reads the UI recipe's pinned commit from `onekvm-ui` on the runner. That commit can
be on any branch. Because the runner holds
private sources and a pull request from a fork can bring its own workflow and target
any runner label:

- register the runner only in a runner group restricted to this repository;
- always require approval before workflows from outside contributors run;
- before approving, check whether the pull request adds or changes
  `.github/workflows/`.

## Directories

| Path | Contents |
| --- | --- |
| `scripts/` | Scripts called by Make and kas; `scripts/x86/` holds the x86 acceptance scripts and `scripts/tests/` the host unit tests |
| [`tools/`](tools/README.md) | Tools run by hand: latency clock, media frame-rate clients, device diagnostics, NFS setup and more |
| [`docs/`](docs/en/README.md) | Design and process documents (English and Simplified Chinese), see below |

## Documentation

| Topic | Documents |
| --- | --- |
| Build and development | [Debug builds](docs/en/debug-build.md), [component recipes](docs/en/component-owned-oe-recipes.md), [patch ownership](docs/en/oe-patch-ownership.md), [package architectures](docs/en/package-architectures.md), [prebuilt Core](docs/en/core-prebuilt.md), [Core PGO](docs/en/core-pgo.md), [hardware optimization](docs/en/hardware-optimization.md), [screen app build](docs/en/screen-app-build.md) |
| Signing and updates | [Boot trust chain](docs/en/boot-trust.md), [release verification algorithms](docs/en/verification-policy.md), [install image signing](docs/en/install-image-signing.md), [kernel module identity](docs/en/kernel-module-identity.md), [optional kernel module persistence](docs/en/kernel-module-persistence.md), [extension CI](docs/en/extension-ci.md) |
| System services | [Diagnostics service](docs/en/diagnostics.md), [network-online detection](docs/en/network-online.md), [default NTP](docs/en/ntp-defaults.md) |
| NanoKVM | [Early boot](docs/en/nanokvm-early-boot.md), [boot compression](docs/en/nanokvm-boot-compression.md), [optional SDIO idle management](docs/en/nanokvm-sdio-idle.md) |
| NanoKVM Pro | [A/B and Recovery](docs/en/nanokvm-pro-ab-recovery.md), [SD image](docs/en/nanokvm-pro-sd.md), [hardware crypto](docs/en/nanokvm-pro-crypto.md), [local input](docs/en/nanokvm-pro-input.md), [watchdog](docs/en/nanokvm-pro-watchdog.md), [wireless](docs/en/nanokvm-pro-wireless.md) |
| NanoKVM Go | [Boot](docs/en/nanokvm-go-boot.md), [boot failure recovery](docs/en/nanokvm-go-recovery.md) |

## License and security reports

The layers, scripts and documents owned by this project use the
[GNU GPLv3](LICENSE). Component licenses follow their repositories and recipes:
`onekvm-ui` is `GPL-3.0-only`, `onekvm-video-v4l2` is `GPL-2.0-or-later`, and Core,
vendor firmware and SDK binaries are marked `CLOSED` in their recipes. See
[SECURITY.md](SECURITY.md) to report vulnerabilities.
