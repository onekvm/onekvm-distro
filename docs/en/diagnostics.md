# Standalone diagnostics service

English | [简体中文](../zh/diagnostics.md)

The machine packages for NanoKVM, NanoKVM Pro, NanoKVM Go, and PicoKVM all install
the same set of diagnostics files from
`meta-onekvm-bsp/recipes-onekvm/onekvm-machine/machine/`:

| File | Installed path | Role |
| --- | --- | --- |
| `diagnostics-job` | `/usr/libexec/onekvm/diagnostics-job` | Common entry point: accepts requests, runs jobs, and performs post-run cleanup |
| `collect-diagnostics` | `/usr/libexec/onekvm/collect-diagnostics` | Collects logs and hardware state and packages the archive |
| `onekvm-diagnostics@.service` | systemd unit directory | `Type=oneshot` collection template |

Collection runs under systemd, independent of Core, the device screen, and
networking, and continues even if the caller exits. The service is not enabled at
boot, has no timer, and never triggers automatically on faults; collection runs
only on explicit request and never uploads or sends logs automatically.
`TimeoutStartSec=300`. `ExecStopPost` cleanup runs on success, failure, and
timeout.

| Target | Invocation | Output |
| --- | --- | --- |
| `runtime` (Web UI) | `diagnostics-job start runtime` | ZIP stays in `/var/tmp/onekvm/diagnostics/jobs/<UUID>/` for web download |
| `boot` (device screen) | `diagnostics-job start boot` | Archive is additionally saved to `/boot/onekvm-diagnostics.zip` |

Omitting the target defaults to `runtime`.

## Jobs and reuse

- `start` decides whether to create or join a job under
  `/run/onekvm-diagnostics/request.lock`. If a `queued` or `running` job already
  exists, it returns the same UUID without reporting busy and without collecting a
  second time. Callers can join while systemd has accepted but not yet activated
  the unit, during collection, during service restoration, and while writing the
  ZIP.
- A new job asynchronously starts `onekvm-diagnostics@runtime:<UUID>.service` or
  `onekvm-diagnostics@boot:<UUID>.service`. Both `ExecStart` and `ExecStopPost`
  derive the target and UUID from `%i` rather than reading current-job pointers.
  Cleanup also checks `INVOCATION_ID`, so a joining instance never restores the
  original job's services or overwrites its state.
- Different targets share one job. A `runtime` request joining a `boot` job can
  download the resulting ZIP directly; a `boot` request joining a `runtime` job
  writes `boot-requested` so the same ZIP is copied to `/boot` once built, and the
  job is marked complete only after `/boot` saving succeeds.
- Requesting `boot` requires `/boot` to be mounted; otherwise only that request is
  rejected without affecting an active job.

## Collected data

Exports read only logs, cached bridge identity, and hardware state, including Core
exit status and restart counts as well as status and logs for persistence,
firstboot, tmpfiles, and screen services. Core queries use bounded timeouts.
Collection sets `ONEKVM_DIAGNOSTICS_FIRMWARE=0`, does not read raw flash that
requires exclusive bridge access, and does not stop or restart Core, video, or
extensions. Raw firmware dumping belongs to standalone firmware tools.

Additional behavior for the `boot` target:

- The ZIP is built in the job directory first, copied to a temporary file under
  `/boot`, verified byte-for-byte, atomically renamed into place, and flushed with
  `sync`. Failures never overwrite a previously complete ZIP. On success,
  `boot-archive` is written with the saved path.
- If Core is not running while `onekvm-watchdog.service` is active, collection
  pauses the watchdog beforehand so its 60-second timeout does not interrupt the
  export, and restores it during cleanup regardless of outcome. This never starts
  or restarts Core.

## State files

| Path | Contents |
| --- | --- |
| `/var/tmp/onekvm/diagnostics/jobs/<UUID>/state` | `queued`, `running`, `done`, or `error` |
| `/var/tmp/onekvm/diagnostics/jobs/<UUID>/log` | Progress log, ending with `ONEKVM_DIAGNOSTICS_ARCHIVE=<path>` |
| `/run/onekvm-diagnostics/current` | Global active job index |
| `/run/onekvm-diagnostics/runtime.current`, `boot.current` | Most recent started or joined UUID for that target, used only for mutual exclusion and inspection |

## Entry points

- **Web UI**: Authenticated users start a `runtime` job through the Core API,
  stream progress logs in the browser, and download the ZIP when complete. Core's
  job status and download endpoints use the same entry point.
- **Device screen**: The device screen app `onekvm-device-screen-display`
  (installed on NanoKVM Pro, NanoKVM Go, and PicoKVM) opens an export confirmation
  dialog when the OneKVM logo is tapped five times within three seconds on the
  initialization page; after initialization, the entry is under Settings ->
  Recovery. Opening or canceling the dialog does not collect; tapping Export
  starts a `boot` job. This entry point is available only to the built-in
  initialization page and built-in settings app, regardless of whether Core is
  running; extension apps and public D-Bus `Set` calls cannot invoke it. See
  [onekvm-screen-display](https://github.com/onekvm/onekvm-screen-display) for the
  implementation.
- **Shell**: Generate a UUID before starting the template unit directly:

  ```sh
  diagnostics_id=$(cat /proc/sys/kernel/random/uuid)
  systemctl start "onekvm-diagnostics@boot:${diagnostics_id}.service"
  ```

  `systemctl start` waits for the unit to finish; add `--no-block` to return
  immediately. When an active job already exists, a direct unit invocation also
  joins it and logs the reused UUID to the journal; callers that need the UUID
  reliably should use `diagnostics-job start`.

Diagnostics cannot recover in-memory journal entries lost across prior reboots and
do not alter log persistence policies.
