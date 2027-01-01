# NanoKVM early boot

English | [简体中文](../zh/nanokvm-early-boot.md)

This page covers microSD boot, initramfs and systemd base initialization.
For compression formats and load limits, see [Boot compression](nanokvm-boot-compression.md).

## SG2002 microSD compatibility testing

Set `ONEKVM_NANOKVM_SD_25MHZ = "1"` in the `local_conf_header` section of a local
kas configuration to cap the SD0 bus at 25 MHz in both U-Boot and Linux. The default
is `"0"`. This option applies only to `onekvm-nanokvm` and leaves the SD1 Wi-Fi
settings and the SD0 controller input clock unchanged.

Test with `fip.bin` and the active slot's FIT from the same build. Look for
`NanoKVM: SD0 clock limit 25000000 Hz` on the U-Boot serial console and
`f_max=25000000` in the Linux mmc0 log. Both values are limits. The clock divider
may produce a lower rate. Check `/sys/kernel/debug/mmc0/ios` for negotiated settings
when the kernel exposes that file.

## PCIe OLED boot diagnostics

Enable `ONEKVM_NANOKVM_PCIE_DIAGNOSTICS = "1"` only on **SG2002 NanoKVM PCIe**.
It defaults to off. This image uses GPIOA15, 22 and 27 directly and skips the
Cube probe on the SD1 pads. Never use it on Alpha, where GPIOA27 connects
to the controlled host's reset line.

Use the FIP and FIT from the same diagnostic build. After DDR initialization,
the C906L resets the panel and probes GPIO I²C address `0x3c` up to four times.
The whole panel briefly lights before showing text. Record the STA LED and
panel from before power-on. Note the last pair of lines or any repeating
sequence. Some stages may pass too quickly to see.

| Panel | Progress |
|---|---|
| `ONEKVM / DDR OK` | C906L is running and has written the first frame |
| `UBOOT / SD INIT`, `SD CARD / READ ENV` | U-Boot is selecting SD0 or reading the boot environment |
| `SD CARD / LOAD FIT` | U-Boot imported the environment and is starting sdboot |
| `LINUX / START` | Linux reached early device tree setup. Card enumeration and expansion are still unconfirmed |
| `SD ERROR / INIT FAIL`, `ENV READ`, `ENV FORMAT` | Card selection, environment read or import failed |
| `BOOT STOP / CHECK FIT` | sdboot returned. Check boot files and loading |

U-Boot and Linux publish the stage at offset `0x800` in the OLED shared page.
C906L reports a completed I²C frame at `0x880`. The physical addresses are
`0x8fff0800` and `0x8fff0880`. When both read `0x4f4b0004`, Linux has reported
stage 4 and the C906L has written its frame. A high halfword of `0xdead` in the
result indicates a failed stage write. Updates stop when a Linux display client
takes over. I²C acknowledgement cannot prove that pixels lit. The normal
`seq/ack` only confirms command consumption.

The C906L executes a flat binary from the FIP without applying ELF dynamic
relocations. Diagnostic builds disable PIE and store both lines of text inline
in the stage table. Check the table and text in the FIP payload, then verify
both stage values on the board. A string search can miss invalid pointers.

With a matching FSBL built with `NANOKVM_PCIE_DIAGNOSTICS=y`, STA pulses once
before loading DDR parameters and twice after DDR initialization returns.
U-Boot and Linux then take control of STA. The pulses are unavailable if the
BootROM cannot load the FSBL. The diagnostic build selects the ND
clock profile and passes `NANOKVM_PCIE_DIAGNOSTICS=y` to the FSBL. Older
FSBL revisions ignore the flag and provide no STA progress indication.
The SD0 speed limit is independent.

## initramfs

### Parameter parsing

`initramfs-framework` loads parameter-parsing functions from `/usr/lib/onekvm/initramfs-bootparams`
(`meta-onekvm/recipes-core/initrdscripts/`). The functions use shell builtins only and do not spawn
`cut`, `sed`, or pipe processes per parameter; the same applies to module names and backup-file
checks. They preserve the framework's `bootparam_*` interface, dot/hyphen conversion in parameter
names, bare flags, double-quoted values containing spaces, and last-value-wins override rules.

The parser does not bypass the installer, storage layout validation, Recovery, the read-only root,
or the overlay mount. It belongs to `initramfs-framework-base` together with `/init`, and both must
be updated together when packaging initramfs.

```sh
python3 -m unittest discover -s scripts/tests -p test_initramfs_bootparams.py -v
```

### Boot FAT check

Firstboot on NanoKVM and NanoKVM Pro (`onekvm-nanokvm-firstboot`, source at `firstboot/boot-fat.sh`
in [onekvm-nanokvm-sg200x-machine](https://github.com/onekvm/onekvm-nanokvm-sg200x-machine)) runs
one offline check before mounting the boot FAT partition for the first time:

| Result | Behavior |
| --- | --- |
| `fsck.fat -n` passes | `clean` |
| Errors found | Repair once with `fsck.fat -a`, then re-check with `-n`; `repaired` if the re-check passes |
| Repair or re-check fails, device already mounted, or checker missing | `failed` |

Each invocation has a 15-second timeout. Status, reason, and check output are written to
`/run/onekvm-boot-fat/`. The check result does not block boot; on `failed`, Recovery's initramfs
skips boot counting and automatic Recovery for that boot, while explicit Recovery triggers remain
unaffected. `PATH` is not yet exported early in `/init`, so the checker and `timeout` must be
invoked by absolute path: on musl, `timeout`'s default search path does not include `/sbin`.

### Preserving `/run`

Because `overlayroot` switches root directly and skips the framework's finish module, it must also
move the `/run` tmpfs into the new root (`0007-overlayroot-preserve-runtime-tmpfs.patch`). The tmpfs
is created with `mode=0755,nodev,nosuid`. Initramfs state such as `/run/onekvm-boot-fat/` therefore
remains readable in the normal system while staying in RAM only, never written to the persistent
overlay.

### Slot health check package

`onekvm-rauc-health` auto-enables only `onekvm-rauc-health.service` and `onekvm-boot-success.timer`.
`onekvm-rauc-failure.service` is a static unit triggered only by `OnFailure=`; it must not be listed
in `SYSTEMD_SERVICE`, or generated install scripts will start it directly during upgrades, marking a
healthy slot bad and rebooting.

## User data storage

### Read-only F2FS inspection

`/mnt/storage` on NanoKVM is the `/storage` subdirectory of the userdata partition, and the root
overlay upper layer also resides on userdata. Remounting a single bind mount read-only still leaves
other writable entry points able to write to the same partition.

- A cleanly unmounted F2FS volume mounted `ro` does not start background GC.
- For an uncleanly unmounted volume whose underlying block device is writable, recovery or orphan
  inode cleanup may still write to disk, and unmount commits a checkpoint.
- `ro,norecovery` skips fsync data replay; updates after the last checkpoint may not be visible, and
  orphan cleanup may still write to disk.
- Remounting an active filesystem from `rw` to `ro` syncs pending writes first.

To inspect an offline image unmodified, create a read-only block device with `losetup --read-only`
first, then mount it with `ro,norecovery`. Perform recovery on a writable copy.

### On-demand writes

On NanoKVM SD boot, p4 is F2FS mounted at `/mnt/storage`. After early configuration and slot health
checks finish, `onekvm-nanokvm-userdata.service` runs `onekvm-extension-host storage-mode boot`,
entering on-demand write mode by default: config saves, RAUC installs and slot marking, extension
and opkg transactions, application deployments, media uploads, and device file operations share a
write window. Storage is synced when the window closes; when no write window is active and no
extension requests continuous writes, the partition is remounted read-only.

- systemd can persist service and plugin startup links, automatic time synchronization, the time
  zone and the static hostname under `/etc`. Hold the write lease until the D-Bus request completes.
  Starting or stopping a system service alone leaves its startup links unchanged.
- On the first SSH connection, `dropbearkey.service` holds its own write lease while creating the
  host key directory and generating the key. Existing keys are reused. The SSH session itself does
  not hold this lease.
- RF switch state and DHCP server leases are restored into `/run/onekvm-system-state`. A path
  unit copies changes back during a short write window. Time synchronization updates a
  timestamp under `/run/onekvm-timesync-clock` and saves it only when newer and writes
  are allowed. Explicit read-only mode keeps these changes in memory for this boot.
- The matching extension host runs the systemd random seed tool under the storage locks.
  Shutdown uses the local locks because the write socket may already be stopped. In explicit
  read-only mode, the stored seed is mixed without entropy credit and remains unchanged.
- The extension host rebuilds the holder list from the selected versions of enabled extensions. On
  disable, a short write window covers final state writes and process exit; permissions approved at
  install time are retained for the next enable.
- Query failures, pending extension transactions, or any other active write window prevent switching
  back to read-only.
- RAUC opens its history file only during write events
  (`0002-lease-nanokvm-userdata-for-mutations.patch`), storing history at
  `/data/rauc/rauc-history.log`.
- Storage remains writable while a writable virtual disk or MTP connection is active, and can return
  to read-only after disconnect or unmount.
- Extensions requiring continuous background writes declare the `storage-continuous-write`
  permission; see `docs/extension-storage-write-v1.md` in
  [onekvm-extension-host](https://github.com/onekvm/onekvm-extension-host).

Interactive root logins show a one-line yellow `kvmfs` hint, separated from the
system information by a blank line. Logging in leaves the policy unchanged.
With `auto`, an idle mount normally reports `ro` and services can request writes.
Selecting `kvmfs ro` explicitly denies new write requests. In
`/proc/self/mountinfo`, check the superblock options after ` - f2fs` on the
`/mnt/storage` line. Both the root overlay and the per-mount options may still show `rw`.

| Admin command | Effect |
| --- | --- |
| `kvmfs` or `kvmfs status` | Show the policy, current access and plugins that need continuous writes, or the query error |
| `kvmfs --help` | Show commands and how to edit files |
| `kvmfs --text` | Show readable text, the default in a terminal |
| `kvmfs --json` | Print JSON, the default in pipes and redirected files |
| `kvmfs rw` | Keep writable across reboots |
| `kvmfs auto` | Restore on-demand writes |
| `kvmfs ro` | Force read-only; rejected if active writers exist |
| `kvmfs holders` | List enabled plugins that need continuous writes and their versions. Temporary writes are excluded |
| `onekvm-extension storage-with-write <command>` | Run a command inside a write window to modify persistent files from a shell |

Replacing a running `onekvm-extension-host` during debugging can leave the old
process holding a deleted file. This can prevent a read-only remount even when
`kvmfs holders` is empty. If the reconciliation service reports `mount point is busy`
and the host's `/proc/<PID>/exe` points to a deleted file, restart `onekvm.service`
when a brief console interruption is acceptable. Run `kvmfs` to confirm storage
returns to read-only when idle.

On-demand mode is enabled only on NanoKVM SD p4 (the service is conditioned on
`overlayrootrwdev=/dev/mmcblk0p4`). Legacy application components whose root lacks the userdata
write protocol marker (`/usr/share/onekvm/*userdata-write-protocol`) stay writable. Recovery and
network boot do not run this service.

## systemd base initialization

### udev on low-memory machines

The low-memory policy (`meta-onekvm-bsp/recipes-core/systemd/systemd-low-memory-boot.inc`) clears
credential imports for systemd services. Because udev rules come from the image and installed
packages, udevd no longer pulls in `systemd-udev-load-credentials.service`, and the service is
removed from `sysinit.target`. The unit file itself is kept; if rule credential imports are
restored, boot dependencies must be restored as well.

udevd runs with `--resolve-names=late`, resolving OWNER/GROUP names only when a rule matches rather
than resolving all rules at boot. Rules and permission assignments work as usual, including
explicitly started continuous hotplug.

### Static device nodes

When an image is built without runtime `systemd-sysusers.service`, users and groups are fixed at
build time, so only one full `systemd-tmpfiles-setup-dev.service` runs instead of pulling in the
earlier `--graceful` pass (`systemd-tmpfiles-setup-dev-early.service`). The kept unit is ordered
directly after `kmod-static-nodes.service` and still before `local-fs-pre.target`, udevd, and
`sysinit.target`. All tmpfiles declarations, static nodes, and permissions stay unchanged; the early
unit is kept for explicit invocation.

Images compiled with runtime sysusers retain the upstream two-pass flow. When modifying this policy,
compare the generated nodes, device numbers, permissions, and ownership across both orderings rather
than checking service duration alone.

### Network configuration and DNS

NanoKVM needs access to persistent configuration before preparing networking. On first boot,
`prepare-onekvm-device-nanokvm-config` migrates `/etc/onekvm` to persistent config and replaces it
with a symlink, preserving existing symlinks thereafter; it creates the extension config directory
if missing and fixes its permissions if not `0700`. The generic persistence service checks both
locations later as well.

`onekvm-network-config-prepare.service` generates `/run` configs for networkd and resolved first and
is ordered before `systemd-networkd.service` and `systemd-resolved.service`. If resolved starts
ahead of it, resolved keeps runtime state without global DNS loaded; when Core sees unchanged
generated file content, it does not reload resolved, so name resolution or time sync can fail even
when the servers in the file are correct. During verification, inspect resolved's active DNS and
post-reboot domain resolution rather than only reading back the files.

## Single-core boot ordering

The `onekvm-single-core` machine group (NanoKVM, PicoKVM; see
`meta-onekvm-bsp/conf/machine/include/onekvm-single-core.inc`) runs near full CPU utilization from
PID 1 until Core starts. Moving hardware initialization earlier or tuning parallel ordering does not
start Core sooner; only removing or deferring CPU work before Core is effective.

### Deferral and boot-time idle weight

| Work | Ordering | Boot-time `StartupCPUWeight=idle` |
| --- | --- | --- |
| `systemd-resolved`, `systemd-timesyncd`, `systemd-networkd-persistent-storage` | `After=onekvm-ready.target` | Yes |
| Serial login | `After=onekvm-ready.target` | Yes |
| zram; NanoKVM MMF module loading and OLED module | `After=onekvm.service` | Yes |
| NanoKVM GPIO power provider | `After=onekvm.service` | No |
| `onekvm-discovery`, `onekvm-extension-host`, `system-onekvm-extensions.slice` | Original order | Yes |

Ordering and weights are installed by `systemd-single-core-boot.inc` and each machine's boot-tuning
recipe (`onekvm-device-nanokvm-boot-tuning`, `onekvm-picokvm-boot-tuning`); NanoKVM's MMF module
unit is shipped by `onekvm-video-soph-mmf`.

- Ordering resolved and timesyncd only after `onekvm.service` still causes CPU contention while Core
  handles the first request. While resolved is not running, musl queries to the local stub fail
  immediately without blocking.
- Web login does not need video. Before opening a video source, Core checks that MMF modules are
  loaded and the LT6911 lock is free (see
  [onekvm-video-soph-mmf](https://github.com/onekvm/onekvm-video-soph-mmf/blob/main/docs/zh/video-pipeline.md)),
  so it does not wait for module loading. Core discovers the power provider in the background, and
  D-Bus activation waits for Core startup to complete.
- `StartupCPUWeight=idle` (cgroup `cpu.idle`) restricts these units during boot to idle CPU left by
  Core and the first login, restoring normal weight after boot completes. Resident services must not
  stay idle permanently, or they will be starved of CPU under full streaming load.
- Do not use `CPUSchedulingPolicy=idle`. Once any unit sets a CPU weight, systemd enables the cpu
  controller on `system.slice`, placing each service in its own cgroup; `SCHED_IDLE` yields only
  within its own group, while the group itself still shares CPU evenly with Core at weight 100.

### Removing unused boot work

`systemd-single-core-boot.inc` removes or disables:

| Category | Units |
| --- | --- |
| generator | gpt-auto, imds, import, factory-reset, ssh, system-update |
| socket | ask-password, creds, factory-reset, mute-console; NanoKVM preset also disables report-basic, report-cgroup |
| path / mount | ask-password agent path units, `sys-fs-fuse-connections.mount` (the kernel still auto-loads FUSE when `/dev/fuse` is opened) |
| sysinit | `systemd-journal-flush` (journal is in `/run` only), `dev-mqueue.mount`, `sys-kernel-debug.mount` (no consumers; POSIX message queues do not depend on this mount) |

Because initramfs already mounts the overlay root read-write, `systemd-remount-fs` is skipped with
`ConditionPathIsReadWrite=!/`; read-only roots (such as some NFS boots) still remount. The fstab
generator pulls it in even if fstab omits `/`, so editing fstab has no effect. `machined`,
`importd`, and the storage provider are kept for container extensions.

### Firewall units

The following rules apply to all machines:

- When `onekvm-cli` supports `--needed`, the Core recipe installs
  `ExecCondition=+/usr/bin/onekvm-cli request system config apply firewall --prepare --needed`
  (`50-onekvm-firewall-needed.conf`) on `onekvm-firewall-modules.service` and
  `onekvm-firewall.service`. When the firewall is disabled and no leftover OneKVM chains exist, it
  is skipped at boot and started later when tried/enabled. Older CLIs do not recognize this option
  and would erroneously skip when policies are enabled, so the condition is installed only alongside
  a supporting CLI. The `+` prefix avoids sandboxing a read-only check. For firewall policy details,
  see `docs/firewall.md` in the `onekvm-core` repository.
- `onekvm-firewall-modules.service` is ordered after `onekvm-persistence-modules.service` to reuse
  its module index check, ensuring `depmod` runs only once even on the first boot after a slot
  switch.

## Measurement

- Record `/init` entry, each module's entry and exit, PID 1 start, `basic.target`, and HTTPS
  listener READY separately. Use raw kernel timestamps for initramfs and systemd monotonic
  timestamps for services; journal reception timestamps after early-message replay cannot substitute
  for original execution times.
- Measure landing-page readiness the way a browser does: keep a single request waiting for a
  response once TCP connects. `onekvm.socket` listens immediately at boot, so the kernel completes
  the handshake before Core accepts connections; `curl`'s `--connect-timeout` includes the TLS
  handshake, and repeated short-timeout reconnects only leave dead connections for Core to drain
  sequentially, making readiness look later than it is.
- Keep all other stages unchanged during per-stage tests, and run final comparisons on images
  without debug timestamps. Login, SSH collection, and browser streaming during boot contend for the
  single CPU core and should run only after boot tasks complete.
- Verify web READY, completion of all background tasks, and the first valid video frame in the
  browser separately.
- Compare by alternating reboots on the same device and root filesystem. Changes may be prototyped
  with `/etc` drop-ins or masked units; when measuring in separate batches, compare only within-batch
  deltas.
