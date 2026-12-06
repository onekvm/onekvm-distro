# NanoKVM NFS deployment channel

English | [简体中文](README.zh-CN.md)

This export is a read-only transport from an NFS server to a NanoKVM
device. Use `install.sh` in this directory; do not run concurrent
`opkg` commands manually:

```sh
NFS_HOST=root@<nfs-server> DEVICE_HOST=root@<device> \
  tools/nfs/install.sh PACKAGE.ipk...
```

- Host export: `/srv/nfs/onekvm/deploy`
- Device mount: `/mnt/onekvm-deploy`
- Per-install staging: `incoming/<UTC timestamp>-<pid>/`
- Device lock: `/run/lock/onekvm-nfs-deploy.lock`

Successful batches are removed by default. Failed batches are retained for
inspection. Do not use the neighboring `nanokvm*` exports for package staging;
those directories are NFS root filesystems.

## Setup

The unit and export files are templates. Replace `@NFS_SERVER@` with the NFS
server address and `@DEVICE_ADDRESS@` with the NanoKVM address before
installing them.

On the NFS server:

```sh
install -d -m 0755 /srv/nfs/onekvm/deploy
sed 's/@DEVICE_ADDRESS@/<device-ip>/' onekvm-deploy.exports \
  > /etc/exports.d/onekvm-deploy.exports
exportfs -ra
```

On the NanoKVM, after copying `mnt-onekvm-deploy.mount` and
`mnt-onekvm-deploy.automount` to the device:

```sh
sed 's/@NFS_SERVER@/<nfs-server-ip>/' mnt-onekvm-deploy.mount \
  > /etc/systemd/system/mnt-onekvm-deploy.mount
install -m 0644 mnt-onekvm-deploy.automount /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now mnt-onekvm-deploy.automount
```
