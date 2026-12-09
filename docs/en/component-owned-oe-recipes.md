# Component-owned OpenEmbedded recipes

English | [简体中文](../zh/component-owned-oe-recipes.md)

Component repositories maintain their own source code, recipes, and packaging
files. The distro manages version locks, shared classes, BSPs, image assembly,
signing, and package feeds. Source fixes are committed directly to their owning
repositories rather than applied as OE patches against first-party source.

## Layers and lock files

Each component layer lives at `oe-recipes/` in its repository, with recipes under
`recipes-onekvm/<component>/`. Each layer declares a unique collection name, its
actual dependencies, and the same `LAYERSERIES_COMPAT` as the distro layers. The
shared `onekvm-extension.bbclass` stays in the distro to avoid duplication or
circular dependencies. The Python code used for extension validation and packaging
lives in [`meta-onekvm/lib/onekvm/extension.py`](../../meta-onekvm/lib/onekvm/extension.py).

| Lock file | Contents | When loaded |
| --- | --- | --- |
| `kas/components.lock` | Components required by system images | Every build |
| `kas/components-machines.lock` | Machine-specific system components | Matching machine configuration, or when a requested recipe or debug source matches |
| `kas/components-extensions.lock` | Public optional extensions | When a requested recipe, extension, or debug source matches |
| `kas/components-local.lock` | Extensions developed on this machine; ignored by Git and optional | Same as the optional lock |

When the optional private layer is present, the build entry point also reads its
component lock using the same rules as the optional lock.

`kas/components-local.lock` builds extension repositories that are not in the
locks above, such as a third-party developer's own extension: keep the
repository in the workspace (next to `onekvm-distro`), add one line to this file,
and build it with `make build extension <key>` without changing a tracked lock.
Use `file:///sources/<repo>` as the URL; when you only build the debug source,
the commit may be 40 zeros. A repository must not also appear in another lock.
Set `ONEKVM_LOCAL_COMPONENT_LOCK=<absolute path>` to use another file;
`make config show` prints the path in use.

Each line is `|`-delimited:

| Column | Contents |
| --- | --- |
| 1 | Key; extensions can be built with `make build extension <key>` |
| 2 | Repository name, also used as the workspace directory name and debug source name |
| 3 | Fetch URL; `file:///sources/<repo>` fetches from the workspace checkout |
| 4 | Pinned commit (40-character SHA) |
| 5 | Layer path |
| 6 | Recipe PNs, comma-separated |
| 7 | Optional: release branch from which kas and recipes fetch the pinned commit (HTTPS URLs only) |
| 8 | Machine and optional locks only: extra recipes or targets that trigger loading this layer, such as runtime recipes or `packagegroup-onekvm-feed-tools` |
| 9 | Machine lock only: machines that load this layer by default, comma-separated |

`make build extension <ID>`, `make build package <PN>`, `make feed build`, and
debug sources load matching optional layers automatically. When opening a shell
for recipe maintenance, preload layers with `ONEKVM_COMPONENT_TARGETS`:

```sh
ONEKVM_COMPONENT_TARGETS=onekvm-extension-ddns make dev shell
```

`scripts/generate-component-kas.sh` generates kas layer entries from these locks
and sets `ONEKVM_COMPONENT_SRCREV` and `ONEKVM_COMPONENT_GIT_URI` for each
recipe; generated files live only under `.oe/`. Component recipes consume source
via these two variables instead of hardcoding their own commit. Released recipes
and their first-party source must come from the same pinned commit; `AUTOREV`,
local `HEAD`, and permanent `externalsrc` are not used.

Multi-source recipes separate component and third-party revisions and preserve
`SRCREV_FORMAT`. For example, the MMF backend, runtime, and modules share a
component layer, while the Sophgo MPI, sensor, and osdrv sources for runtime and
the osdrv source for modules are each pinned independently and must not be
overwritten by the backend commit. Kernels are integrated by the distro BSP
layers.

For debug worktrees and local mirrors of pinned commits, see
[Debug builds](debug-build.md).

## Extension program dependencies

Extensions depend directly on the actual program package via `RDEPENDS` rather
than adding a dependency-only `${PN}-runtime` wrapper package. Build-time
dependencies and `RPROVIDES` do not replace an installable payload. This rule
applies to all extensions and machines.

| Extension | Program package | Provider |
| --- | --- | --- |
| Tailscale | `tailscale` | meta-networking recipe plus a bbappend in the extension repository |
| ZeroTier | `zerotier-one` | Subpackage of the extension recipe |
| NetBird | `netbird` | Subpackage of the extension recipe |
| EasyTier | `easytier` | Subpackage of the extension recipe |
| Rathole | `rathole` | Subpackage of the extension recipe |
| VNT | `vnt` | Subpackage of the extension recipe |
| FRP | `frpc` | Standalone recipe in the extension repository |
| Cloudflare Tunnel | `cloudflared` | Standalone recipe in the extension repository |
| Pangolin | `pangolin-newt` | Standalone recipe in the extension repository |
| NPS | `npc` | Standalone recipe in the extension repository |
| DDNS | `ddns-go` | Standalone recipe in the extension repository |

- A program's Go modules, crates, and licenses are maintained alongside the recipe
  that provides it.
- Controllers invoke the program at its installed path; the extension host manages
  the daemon lifecycle without launching a second service.
- Tailscale depends on the `tailscale` package containing the binary, not the
  service-config-only `tailscaled` subpackage.
- The Samba runtime contains a privileged manager, unit, and configuration; it is
  an actual service package and should be kept.
- When splitting or renaming program packages, handle retirement of old packages,
  file ownership, and installation order, setting replaces, conflicts, and version
  constraints as needed. Package feeds and offline `.ipks` bundles must resolve
  direct dependencies; do not use broad cleanup scripts that remove shared
  programs.

## Optional read-only runtime image

API v2 extension recipes can inherit `onekvm-extension-runtime-image`:

- The install task places the manifest, web pages, and manifest-referenced entry
  points under `${D}${ONEKVM_EXTENSION_ROOT}` as usual.
- Private binaries, libraries, and assets are installed into `bin/`, `lib/`, and
  `share/` under
  `${ONEKVM_EXTENSION_RUNTIME_IMAGE_ROOT}${ONEKVM_EXTENSION_RUNTIME_PREFIX}`. Only
  regular files and readable, traversable directories may be used.
- At runtime, the private payload is accessed through
  `/usr/lib/onekvm/extensions/<id>/`. Dependencies on system programs or libraries
  are still declared in `RDEPENDS`.

The class builds a SquashFS image (LZ4 on SG2002; gzip by default on other
machines), writes the target's OS ID, system version, and architecture into
`extension-release.<id>`, records `runtime/<id>.raw` and its SHA-256 in the
manifest, and automatically depends on the host capability package
`onekvm-extension-runtime-image`. Older systems must first install a signed system
update to gain this capability.

Use `make ONEKVM_MACHINE=<machine> build extension <ID>` and `make feed stage` to
generate a signed package feed; once a device trusts that feed, the extension can
be installed from the marketplace or with `onekvm-extension install <ID>`. Local
IPK/IPKS installs and Web uploads are limited to 32 MiB; larger extensions are
installed from a signed feed. See `examples/runtime-image/` in the
`onekvm-extension-example` repository for an authoring example.

## Ownership

- Extension recipes live in their respective repositories' component layers. The
  distro keeps only a few recipes such as the x86 test-machine smoke fixture
  (`meta-qemu/meta-qemux86-64/recipes-onekvm/extensions/smoke`) and NPU runtimes.
- Source code for NanoKVM machine, firstboot, recovery, and RAUC health lives in
  the machine, recovery, and system-lifecycle repositories respectively, while the
  distro and BSP layers integrate their recipes.
- The extension host `onekvm-extension-host` (Rust) provides the host, CLI,
  systemd/D-Bus policies, and trusted feed configuration. The old manager package
  name and command are kept only for upgrade compatibility; new images depend
  directly on the host.
- Firewall rules are installed by system nftables, and kernel module packages are
  provided per machine by the BSP.

When migrating a recipe into a component layer, remove the old provider and enable
the new layer in the same change so each PN has a single owner; verify version,
architecture, dependencies, payload paths, licenses, QA, pinned-commit builds, and
on-device upgrades. Compare the files actually consumed before unifying revisions
across multiple PNs in the same repository. Keep ownership migrations separate
from feature upgrades in commits.
