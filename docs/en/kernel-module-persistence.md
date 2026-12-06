# Optional kernel module persistence

English | [简体中文](../zh/kernel-module-persistence.md)

Images with kernel magic support additionally isolate `updates/` by build
identity and verify the magic in package control records when seeding,
preventing stale modules with the same release from being mounted again. See
[Image and kernel module identity](kernel-module-identity.md) for metadata and
upgrade rules.

`onekvm-persistence-modules.service` runs after persistence setup and staged
package installation for the current boot finish, and before `onekvm-pre.target`
/ Core. It bind-mounts the current slot's optional module directory to
`/usr/lib/modules/<release>/updates`, validates dependency indexes, and
reapplies static module-loading configuration. Early
`systemd-modules-load.service` may not yet see the updated module tree, so its
exit cannot be treated as proof that subsequent modules have loaded. The
separate OLED loading service also waits for this preparation step.

The script collects module paths from the image baseline and the current slot's
opkg lists. Each path is processed only once; image modules from the read-only
root still take precedence and are copied only when target content differs.
Deduplicating the lists does not alter the existing module source policy.

The dependency index cache is stored in `.onekvm-depmod-state` inside the module
directory and shares the root overlay lifecycle with the index. Any of the
following changes triggers a full `depmod`:

- Kernel release, image build ID, or boot slot changes.
- Modules are added, removed, or replaced, including modules outside `updates`
  and compressed modules.
- Indexes are replaced or missing, or the cache does not yet exist.

Module state records path, size, and nanosecond-precision mtime/ctime. Copying
with preserved mtime or replacing a file with one of the same size therefore
still invalidates the cache. State comparison runs in `/run/onekvm`; when
nothing changed, the persistent cache is not rewritten and `depmod` is skipped.

The new cache is published atomically only after `depmod` succeeds. Publishing
preserves the module state captured before `depmod` ran so new modules installed
concurrently and not yet indexed are not recorded as processed; a subsequent run
will detect the change again. When the directory is already bound, it is neither
remounted nor re-seeded, but the full tree and dependency indexes are still
checked so missing indexes can be repaired by re-running. The boot unit and
on-demand module services serialize preparation via
`/run/onekvm/persistence-modules.lock` to avoid duplicate index generation;
runtime module installations should still invoke `depmod` through package
installation.

Local behavior check:

```sh
python3 -m unittest discover -s scripts/tests -p test_persistence_modules.py -v
```

Hardware performance validation must distinguish initial cache creation from
subsequent cache hits; login, video sessions, and measurement commands should
run after boot tasks complete.
