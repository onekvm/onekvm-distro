# Debug builds

English | [简体中文](../zh/debug-build.md)

Debug builds produce IPKs directly from local Git worktrees, including staged,
unstaged, and untracked changes without requiring a commit first. They do not
modify recipe `SRCREV` or `PR` values and do not write overrides into `kas/`. When
no debug source is selected, builds strictly use the revisions pinned by recipes
and component locks.

## Basic rules

- For non-kernel source maintained by this project, edit the source repository
  directly and debug with `ONEKVM_DEBUG_WORKTREES` instead of adding OE patches.
  Linux kernel and U-Boot may use OE patches; see
  [Patch ownership](oe-patch-ownership.md).
- Run normal builds only through Make. To select a machine for a single command,
  use `make ONEKVM_MACHINE=<machine> ...`; `ONEKVM_MACHINE=... make ...` is
  overridden by `.env`.
- Reuse the machine's existing build directory and wait for its lock. Do not
  create separate directories, change locks, or launch extra containers for ad-hoc
  packaging or parse checks.

Three layers are independent of each other:

| Layer | Location | Contents |
| --- | --- | --- |
| Machine state | `.oe/<machine>/` | Generated kas fragments, revision files, signing material |
| OE build | `MACHINE_BUILD_DIR_<machine>` in `mk/machines.mk` (`/work/build*` in container, `.oe/build*` on host) | Parse cache, sysroots, build and deploy outputs |
| Debug build directory | `${WORKDIR}/onekvm-debug-build/<PN>/<ID>` | `externalsrc` build output for the selected worktree |

`ONEKVM_KAS_STATE_REL` changes only the machine state directory and must stay
under `.oe/`. It does not replace the build lock keyed by `KAS_BUILD_DIR`.

## Selecting debug sources

### One-off: `ONEKVM_DEBUG_WORKTREES`

Comma-separated list. `<repo>` uses the current contents of that repository in the
workspace; `<repo>=<source>` uses one of the sources in the table below;
`<repo>=off` disables the matching entry from `build.conf`.

```sh
ONEKVM_DEBUG_WORKTREES=onekvm-ui \
    make build package onekvm-ui

ONEKVM_DEBUG_WORKTREES=onekvm-ui,onekvm-video-soph-mmf \
    make ONEKVM_MACHINE=onekvm-nanokvm build package onekvm-ui onekvm-video-soph-mmf

ONEKVM_DEBUG_WORKTREES=onekvm-extension-host \
    make build extension host

ONEKVM_DEBUG_WORKTREES=linux-6.18-sg200x \
    make ONEKVM_MACHINE=onekvm-nanokvm build kernel
```

### Build configuration file

Per-machine persistent settings and debug sources go in `build.conf` at the
repository root (not tracked in Git). Copy from
[`build.conf.example`](../../build.conf.example):

```ini
[common]
component_local_mirror = yes

[onekvm-nanokvm-go]
debug.linux-6.18-ax620e = current
debug.onekvm-ui = feat/my-branch
```

`[common]` applies to all machines; `[<machine>]` overrides individual keys.
Machine section names must be registered in `mk/machines.mk`. Unknown sections,
keys, or values cause every Make command to fail with a line number before
starting a build.

| Setting | Values | Equivalent variable |
| --- | --- | --- |
| `machine` | Registered machine; allowed only in `[common]` | `ONEKVM_MACHINE` |
| `edition` | `standard`, `pro` | `ONEKVM_EDITION` |
| `release_channel` | `preview`, `stable` | `ONEKVM_RELEASE_CHANNEL` |
| `component_local_mirror` | `yes`, `no` | `ONEKVM_COMPONENT_LOCAL_MIRROR` |
| `jobs` | Positive integer (default: `$(nproc)`) | `ONEKVM_JOBS` |
| `bb_number_threads` | Positive integer (default: inherits `jobs`) | `ONEKVM_BB_NUMBER_THREADS` |
| `parallel_make_jobs` | Positive integer (default: inherits `jobs`) | `ONEKVM_PARALLEL_MAKE_JOBS` |
| `zstd_threads` | Positive integer (default: `min($(nproc), 8)`) | `ONEKVM_ZSTD_THREADS` |
| `bb_pressure_max_memory` | Non-negative integer (default: `20000`; `0` disables) | `ONEKVM_BB_PRESSURE_MAX_MEMORY` |
| `rust_cache` | `yes`, `no` (default: `yes`) | `ONEKVM_RUST_CACHE` |
| `rust_cache_size` | Size such as `200G` or `50GiB` | `ONEKVM_RUST_CACHE_SIZE` |
| `sstate_mirrors` | `off` or comma-separated `http(s)` / `file` base URLs | `ONEKVM_SSTATE_MIRRORS` |
| `bb_hashserve_upstream` | `off`, `host:port`, or `ws(s)://...` | `ONEKVM_BB_HASHSERVE_UPSTREAM` |
| `debug.<repo>` | See table below | `ONEKVM_DEBUG_WORKTREES` |

Debug source values:

| Source | Source used |
| --- | --- |
| `current` | Current contents of the repository in the workspace, including uncommitted changes |
| `<branch>` | Local branch of that repository. Reuses an existing worktree checked out to that branch if one exists; otherwise creates and reuses `.oe/worktrees/<repo>/<branch>` at build time |
| `/abs/path` | Arbitrary directory |
| `off` | Disables the matching `[common]` setting in a machine section |

Branches must already exist locally; the entry point neither fetches nor switches
existing checkouts. Paths cannot contain whitespace, `|`, `,`, or wildcards.

Precedence (excluding debug sources): Make command line > environment variable >
`[<machine>]` > `[common]` > `.env` > default. When the same variable is set in
both the environment and `.env`, `.env` wins; pass a Make command-line argument
for a one-off override. `make config machine` writes only `.env`; if `machine` is
set in `build.conf`, it notes that `build.conf` takes precedence.
`ONEKVM_DEBUG_WORKTREES` appends to or overrides entries from `build.conf`.

```sh
make CONF=build.go.conf build image sd      # use another config file
make CONF= build package onekvm-ui          # ignore config files for this run
```

`CONF=` works only on the Make command line, with relative paths resolved from the
directory where `make` is invoked. In environment variables and `.env`, use
`ONEKVM_BUILD_CONF=<file>` instead. `build.<name>.conf` files are also ignored by
Git.

`make config show` lists the effective settings and each debug source
(`DEBUG_SOURCE=<repo> <source> <path>`); branch worktrees not yet created are
marked `(created by the next build)`.

The source workspace defaults to the parent directory of `onekvm-distro`; for a
linked worktree located elsewhere, it uses the parent of the primary checkout. Set
`ONEKVM_WORKSPACE_DIR` to use a different workspace.

## Supported repositories

Repository names match directory names in the workspace; `current` reads
`<workspace>/<repo>`. `make workspace setup` clones only the repositories read
directly by recipes; clone component repositories into the workspace yourself
before debugging them.

- **Component repositories**: every repository registered in
  `kas/components.lock`, `kas/components-machines.lock`,
  `kas/components-extensions.lock` (and the optional private layer's component
  lock and the Git-ignored `kas/components-local.lock`) can be used directly.
  Overridden recipes come from that line's `recipes` column, and the component
  layer is also loaded from the worktree. Adding a new component only requires
  registering it in the lock file; put extensions you develop yourself and do not
  register in `kas/components-local.lock`, see
  [Component-owned OpenEmbedded recipes](component-owned-oe-recipes.md).
- **Other repositories**: mappings for kernels, machine packages, video backends,
  drivers, U-Boot, etc. are defined in `case "$source_repo"` inside
  `scripts/kas.sh`.

If an unsupported name is passed, `scripts/kas.sh` prints all supported entries
and exits with status 2 before starting the container.

Debug sources and development repositories for `onekvm-core` work only with the
source recipe in the optional private layer; public builds use
[Prebuilt Core](core-prebuilt.md).

Notable mappings:

| Repository | Behavior |
| --- | --- |
| `onekvm-u-boot` | Overrides per machine: `onekvm-picokvm-uboot` on PicoKVM, `ax620e-uboot` on NanoKVM Pro, `onekvm-go-uboot` on others |
| `linux-6.18-sg200x` | Injects into `linux-sophgo` (`SOPHGO_KERNEL_SOURCE` points to the worktree); defconfig and config fragments still come from the recipe, with no debug PR suffix |
| `linux-6.18-ax620e` | Injects into `linux-ax620e`; the kernel release suffix uses worktree `HEAD` (see below) |
| `osdrv-sg200x` | Overrides only driver source for `onekvm-video-soph-mmf-modules`; add `onekvm-video-soph-mmf` as well when editing module recipes or load scripts |
| EasyTier, Rathole, VNT, NetBird, ZeroTier, JetKVM Cloud extensions | Third-party runtimes are still downloaded, unpacked, and patched per recipe; the entry point replaces only the OneKVM controller, manifest, and web assets via `ONEKVM_EXTENSION_SOURCE` |

For network extensions, `ONEKVM_EXTENSION_SOURCE_REV` records the worktree tree ID
and enters the compile or install task signature, so controller and manifest edits
trigger repackaging.

### AX620E kernel release

The NanoKVM Pro / Go kernel release is `<kernel-version>-onekvm-<7-char-hash>`.
`uname -r`, `/lib/modules/<release>/`, module package names, and vermagic all
use it. Pinned builds derive the suffix from the kernel.org tarball checksum
and the ordered patches applied by `linux-ax620e` for the selected machine.
When debugging `linux-6.18-ax620e`, the suffix uses the first 7 characters of
worktree `HEAD` and adds `-dirty` for uncommitted changes to tracked files.
Module recipes read the release from the built kernel.

## Component locks and local mirror

Component recipes take two inputs: the layer at the pinned commit and the source
compiled by the recipe, both pinned together by component locks in release builds.
To verify a committed but unpushed component commit, use the local mirror:

```sh
ONEKVM_COMPONENT_LOCAL_MIRROR=1 \
    make build extension wake-on-lan
```

kas still checks out the commit listed in the lock file, but fetches it from the
same-named repository in the workspace instead of reading a floating `HEAD`; every
locked component repository must be cloned in the workspace. When local mirror is
enabled, the MMF module recipe also fetches its pinned commit from `osdrv-sg200x`
in the workspace. If the component also has uncommitted edits, add a debug source;
when the lock references other unpushed commits, combine both variables:

```sh
ONEKVM_COMPONENT_LOCAL_MIRROR=1 \
ONEKVM_DEBUG_WORKTREES=onekvm-extension-wake-on-lan \
    make build extension wake-on-lan
```

The generated component fragment lives at `.oe/<machine>/onekvm-components.yml`
and is never written back to `kas/`. Release CI must not set
`ONEKVM_COMPONENT_LOCAL_MIRROR`.

Before starting the container, `scripts/seed-git-mirrors.sh` fast-forwards
branches of OneKVM GitHub repository mirrors in `.oe/downloads/git2` to match
same-named branches in the workspace repositories. Diverged branches and
repositories without a local checkout are still fetched by BitBake. Before a
release, run with `ONEKVM_SEED_GIT_MIRRORS=0` to confirm every pinned commit is
fetchable from GitHub.

### Screen source

`kas/components-machines.lock` pins the screen device layer and service source.
`onekvm-screen-ui-native` installs the shared SDK from the same commit so
extensions that do not load the device layer can also use it.

| Mode | Screen layer, service, and SDK source |
| --- | --- |
| Local mirror | Reads pinned commit `750aa4f` from `onekvm-screen-display` in the workspace. The local Git URL uses `nobranch=1`, so that commit can stay on `public-main`. |
| GitHub | Fetches the same pinned commit from `main`. Until `750aa4f` is on GitHub `main`, this mode cannot fetch that commit. |
| `ONEKVM_DEBUG_WORKTREES=onekvm-screen-display=<branch-or-path>` | Layer, service, and SDK use the selected worktree; service and SDK build via `externalsrc`. |

The PocketJS compiler and the screen host's Cargo Git dependencies use their own
declared Git URLs. Before building the screen host, verify those URLs can fetch
the commits pinned by the recipe and `Cargo.lock`.

When publishing the screen repository, push `750aa4f` to GitHub `main`, after which
local verification configs can turn off the mirror and debug worktree. If
publishing the same commit, keep the existing pin, remote `branch=main`, and local
`nobranch=1`. If publishing a different commit, update both the machine lock and
the fallback `ONEKVM_COMPONENT_SRCREV` in the SDK recipe.

## Development repositories

When no source worktree exists yet, use `make dev repo create` to materialize a
long-lived development repository from a recipe. It runs `devtool modify` inside
the selected machine environment, unpacks the recipe's pinned `SRCREV`, applies
recipe patches, and then cleans up the temporary devtool workspace. The default
recipe is the current machine's `virtual/kernel`, and the default directory is
`.oe/dev-sources/<actual-PN>/`:

```sh
make dev repo create
make dev repo create RECIPE=onekvm-ui
make dev repo create RECIPE=virtual/kernel DIR=/path/to/linux-sophgo
make dev repo list
make dev repo reset RECIPE=virtual/kernel
```

- `DIR` may be an absolute path or relative to the repository root; the target
  must not exist or must be empty. Spaces are allowed; `#`, `|`, `$`, `\`, and `:`
  are not.
- On success, a mapping line is appended to `.env`, for example
  `ONEKVM_DEV_REPO_linux_sophgo=linux-sophgo|virtual/kernel|/path/to/linux-sophgo`.
- Subsequent `make build ...`, `make dev shell`, `make check machine`, and
  `make config kernel` commands automatically attach the mapping via `externalsrc`,
  writing the fragment to `.oe/<machine>/onekvm-dev-repos.yml` with revision
  suffix `.dev<UTC-timestamp>`.
- If the same recipe is also selected by `ONEKVM_DEBUG_WORKTREES`, the debug
  source takes precedence.
- `reset` also accepts the actual PN and only removes the mapping from `.env`
  without deleting the source directory.

## Kernel configuration

`make config kernel` opens kernel menuconfig in the selected machine's OE
environment and saves the delta against the build baseline to
`.oe/menuconfig/<machine>.cfg`. When a local kernel worktree adds Kconfig options
not yet in the pinned revision, pass it as a debug source:

```sh
ONEKVM_DEBUG_WORKTREES=linux-6.18-sg200x make config kernel
```

## Builds and artifacts

`make build package` and `make build extension` run `package_write_ipk` on the
target, followed by `do_rm_work`, leaving only `temp/` logs. `externalsrc` debug
recipes and other recipes listed in `RM_WORK_EXCLUDE` keep their work directories
and incremental compile caches. Neither command builds a full system image; use
`make build image` for images.

```sh
make ONEKVM_MACHINE=onekvm-nanokvm-pro build package onekvm-core onekvm-ui
make ONEKVM_MACHINE=onekvm-nanokvm build package mmf     # machine alias
make build extension rustdesk                            # lock key, host, or full PN
```

IPKs are placed under the build directory shown by `make config show`:
`.oe/<build-dir>/tmp/deploy/ipk/<pkg-arch>/`. Debug package revisions have the
form `<recipe-PR>.debug<UTC-timestamp>`.

## Change detection

- `scripts/kas.sh` computes a tree ID over the entire worktree using a temporary
  Git index. Tracked, staged, new, and deleted files all change the ID; Git-ignored
  files are excluded. The real Git index is untouched.
- Each recipe's last tree ID, worktree identity, and build number are stored
  under `.oe/<machine>/debug-worktrees/`. A change in content or identity gets
  a monotonically increasing UTC timestamp. Otherwise the revision is reused.
- Source-dependent values (debug/dev revision suffix, debug build directory ID,
  network extension source revision, AX620E kernel release suffix) are written
  to `.oe/<machine>/revisions/<PN>`.
  `meta-onekvm/classes/onekvm-debug-revision.bbclass` reads the file and registers
  it as a parse dependency so source changes only re-parse that recipe.
- The generated fragment `.oe/<machine>/onekvm-debug-worktrees.yml` injects
  `externalsrc` only into requested recipes. The workspace is mounted read-only,
  with selected repositories additionally bind-mounted read-write so OE can write
  `oe-devtool-tree-sha1-*`.
- OE does not generate sstate for `externalsrc` recipes. Subsequent builds reuse
  task stamps when source is unchanged.

Each worktree's physical path has its own build directory. Edits and checkouts
within it use incremental compilation. Committing already-built content reuses
the existing tasks. Absolute source paths without Git metadata reconfigure and
rebuild on content changes, including copies that preserve older timestamps.

The first build with the path-based directory populates its cache. Run
`make dev prune-debug-builds DRY_RUN=1` to preview which directories the command
can remove for the selected machine. Omit `DRY_RUN=1` to remove them. The source
must be absent and its original parent directory verifiable. An unavailable
or unmounted parent, or a missing record of its identity, keeps the cache.

To preview cleanup of a legacy commit-based cache, first verify that the
source has been removed and the original parent's filesystem is mounted.
Supply the original repository name, canonical absolute path, full commit,
and parent directory identity.

```sh
LEGACY_DEBUG_REPO=onekvm-ui LEGACY_DEBUG_SOURCE=/path/to/removed-worktree \
    LEGACY_DEBUG_HEAD=0123456789abcdef0123456789abcdef01234567 \
    LEGACY_DEBUG_PARENT_ID="$(stat -Lc '%d:%i' -- /path/to)" \
    make dev prune-debug-builds DRY_RUN=1
```

Use `LEGACY_DEBUG_HEAD=-` for an old source without Git metadata. Use the same
distro checkout and machine settings that created the old cache. To clear old
caches for a worktree that still exists, enter `make dev shell` with the
original build settings and run `bitbake -c clean <PN>`. This clears the
recipe's entire work directory. The next build regenerates its outputs.

## Caches and toolchains

### C/C++

Target C/C++ recipes inherit OE's `ccache` class, provided by `ccache-native`. The
shared cache sits next to `SSTATE_DIR` as `ccache` (`.oe/ccache` by default),
partitioned by target architecture and recipe. Clear a recipe's cache with
`bitbake -c cleanccache <PN>` or `cleanall`. Override the path with
`CCACHE_TOP_DIR`, or disable with `CCACHE_DISABLE = "1"` or
`CCACHE_DISABLE:pn-<PN> = "1"`.

### Rust, Go, and Node.js toolchains

Official prebuilt release packages are used by default. Select globally with
`ONEKVM_TOOLCHAIN=prebuilt|source`, or override individually with
`ONEKVM_RUST_TOOLCHAIN`, `ONEKVM_GO_TOOLCHAIN`, and `ONEKVM_NODE_TOOLCHAIN`, e.g.
`make ONEKVM_RUST_TOOLCHAIN=source build extension host`. Switching changes task
signatures and rebuilds dependent recipes; `source` compiles the toolchain first
when sstate is cold.

| Language | `prebuilt` (default) | `source` |
| --- | --- | --- |
| Rust | `onekvm-rust-bin-native` and official std `onekvm-rust-std` | `rust-native`, `cargo-native`, `libstd-rs` |
| Go | `onekvm-go-modern-native` | `go-cross`, `go-runtime` |
| Node.js | `nodejs-bin-native` | `nodejs-native` |

- Prebuilt Rust uses official built-in targets (such as
  `riscv64gc-unknown-linux-musl`) while still linking dynamically against system
  musl and `libgcc_s`. Warnings about unstable `neon` and `thumb-mode` target
  features on ARMv7 are expected. Tunes without an official std and instrumented
  PGO builds requiring `profiler_builtins` still build std via `libstd-rs`. The
  prebuilt Rust version matches OE's Rust; selection logic is in
  `meta-onekvm/classes/onekvm-rust-toolchain.bbclass`.
- For an individual recipe that needs OE's Go toolchain, set
  `ONEKVM_GO_OE_TOOLCHAIN = "1"`.
- Both debug and release Core builds use the same `[profile.release]` in the Core
  repository. Do not use `DEBUG_BUILD`, `CARGO_PROFILE_RELEASE_*`, or alter LTO
  or `codegen-units` to trade output for compile time.

### Rust cache

The distro globally inherits `onekvm-rust-cache`, covering every recipe inheriting
`cargo_common` (including native and SDK recipes) except `cargo-native`, `rust`,
and `sccache` itself.

| Cache | Location and behavior |
| --- | --- |
| Cargo downloads | `${WORKDIR}/cargo-home` for recipes with BitBake vendoring disabled; vendoring recipes keep OE's `UNPACKDIR/cargo_home` |
| Cargo artifacts | `${B}/target` preserved across reconfigures and retries after failure |
| rustc outputs | sccache, sibling `sccache` directory next to `SSTATE_DIR` by default, capped at 200 GiB, shared across machines, recipes, and build directories |

OE-generated target JSON and std contents are hashed into the cache key,
invalidating Cargo artifacts when they change. During `do_compile`, each recipe
runs its own sccache server over a dedicated Unix socket, prints stats and stops
the server on success, and reaps leftover servers from failed runs before the next
compile; stats are logged in the recipe's `temp/log.do_compile` and
`temp/sccache-stats.json`. Recipes that already define `RUSTC_WRAPPER` receive
only Cargo directory preservation. `bitbake -c clean` and `rm_work` clear
per-recipe Cargo caches without clearing sccache.

```bitbake
ONEKVM_RUST_CACHE_SIZE = "200G"
ONEKVM_RUST_CACHE_DIR = "/work/sccache"
# Disable globally or for a single recipe:
# ONEKVM_RUST_CACHE = "0"
# ONEKVM_RUST_CACHE:pn-onekvm-extension-host = "0"
```

The cache directory must lie on a writable mount inside the build container; the
default path requires no extra mounts.

### Web

`onekvm-ui` and extensions inheriting `onekvm-web` share the Corepack cache
and pnpm store in `web-cache` next to `SSTATE_DIR` (`.oe/web-cache` by default).
Commit `pnpm-lock.yaml` with the source. The build uses the pnpm version in
`package.json` and runs `pnpm install --frozen-lockfile`. For older revisions
that only have `package-lock.json`, it first runs `pnpm import` in the build
copy. The source checkout stays unchanged.

### Shared directories and cleanup

- All build directories share `.oe/downloads` and `.oe/sstate-cache`; the hash
  equivalence database also resides in the shared sstate directory
  (`BB_HASHSERVE_DB_DIR`). Do not create separate `downloads` or `sstate-cache`
  directories inside a build directory.
- Only `onekvm-*` recipes emit `-dbg` packages; no recipe emits `-src` packages
  (`meta-onekvm/conf/distro/onekvm.conf`).
- After every container exit (including failures), `scripts/kas.sh` runs cleanup
  inside the build lock:

| Item | Default retention | Variable (`0` keeps all) |
| --- | --- | --- |
| Unused parse caches `bb_cache*.dat.*` in the build directory | 7 days | `ONEKVM_PARSE_CACHE_DAYS` |
| `tmp/buildstats/<timestamp>` in the build directory | 7 days | `ONEKVM_BUILDSTATS_DAYS` |
| Unread objects in shared sstate (scanned at most once per day) | 30 days | `ONEKVM_SSTATE_DAYS` |

Each parse cache is roughly 1 GiB; a new one is created only when the
configuration hash changes (switching debug repository combinations or kas
configuration), not on debug source edits or kernel commit updates.
`make workspace clean` broadly deletes shared build outputs and is not intended
for routine cleanup.

## Inspecting effective configuration

Routine source edits do not require running `bitbake -e` or a full re-parse. When
adding a worktree mapping, modifying injection logic, or troubleshooting a
configuration issue, inspect the generated fragments under `.oe/<machine>/` first,
then open a shell for that machine:

```sh
ONEKVM_DEBUG_WORKTREES=onekvm-ui \
    make ONEKVM_MACHINE=onekvm-nanokvm dev shell
# Run inside the kas shell:
bitbake -e onekvm-ui | sed -n '/^EXTERNALSRC=/p;/^PR=/p;/^S=/p;/^B=/p'
```

Expected output has `S="/sources/onekvm-ui"` and `PR` ending in
`.debug<timestamp>`.

After modifying injection logic in `scripts/kas.sh`, verify according to scope:

1. Only requested recipes receive `EXTERNALSRC`, with the expected `S`, `B`, and
   debug `PR`.
2. `package_write_ipk` succeeds and the IPK filename includes the debug revision.
3. Repeating a build with unchanged source skips recipe tasks; adding or deleting
   an untracked file updates the revision.
4. Running without debug sources produces no overrides; an unsupported repository
   name exits with status 2.

Host-side unit tests for command dispatch and config parsing live in
`scripts/tests/` (such as `test_make_commands.py`, `test_build_config.py`, and
`test_kas_state.py`) and run without starting OE.

## Deployment

Debug artifacts are application IPKs. During an application debug cycle, do not
modify the kernel, U-Boot, partitions, FIP, or RAUC slots. Copy only the required
IPKs to a test device, install the specific files, and restart only
`onekvm.service`. Do not install debug packages on production devices.

Global `opkg` options must precede the subcommand; otherwise `opkg` may report
only `Malformed package file`. Reinstalling the same version requires
`--force-reinstall`; reverting from a debug package to a lower-versioned release
package also requires `--force-downgrade`. When `/tmp` lacks space, place the IPK
under `/mnt/storage/onekvm/` with a dedicated temporary directory and remove both
after installation:

```sh
install -d -m 0700 /mnt/storage/onekvm/opkg-tmp
opkg -t /mnt/storage/onekvm/opkg-tmp --force-reinstall install \
    /mnt/storage/onekvm/<pkg>_<version>_<arch>.ipk
```

NanoKVM's `opkg` does not accept zstd data archives; `onekvm.conf` globally sets
`OPKGBUILDCMD = "opkg-build -Z gzip"`, so individual recipes do not need to repeat
it.

On NanoKVM A/B images with `onekvm-deploy`, Core, CLI, UI, locale, machine, and
video-backend IPKs can be assembled into a verifiable, rollback-capable deployment
set. When testing application deployment and rollback, also build
`onekvm-persistence`, `rauc-conf`, and `onekvm-rauc-health`. See
[System application deployment](https://github.com/onekvm/onekvm-system-lifecycle/blob/main/deployment/README.md)
for commands and activation conditions.

## Returning to release builds

Unset `ONEKVM_DEBUG_WORKTREES` and remove `debug.<repo>` entries from `build.conf`.
Generated files under `.oe/` may remain; they are not loaded when unselected.

Once changes are confirmed:

1. Commit the changes in the source repository.
2. Pin the recipe `SRCREV` or component lock commit to that commit, updating `PR`
   if needed.
3. Run a release build without selecting any debug source.

Never commit `.oe/`, generated kas fragments, `externalsrc` paths, or temporary
`SRCREV` overrides.
