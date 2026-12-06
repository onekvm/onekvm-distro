# NanoKVM NFS 部署通道

[English](README.md) | 简体中文

该导出目录是从 NFS 服务器到 NanoKVM 设备的只读传输通道。请使用本目录下的
`install.sh`，不要手动并发执行 `opkg` 命令：

```sh
NFS_HOST=root@<nfs-server> DEVICE_HOST=root@<device> \
  tools/nfs/install.sh PACKAGE.ipk...
```

- 宿主机导出目录：`/srv/nfs/onekvm/deploy`
- 设备挂载点：`/mnt/onekvm-deploy`
- 单次安装暂存目录：`incoming/<UTC timestamp>-<pid>/`
- 设备锁：`/run/lock/onekvm-nfs-deploy.lock`

默认会清理成功的批次，保留失败的批次以便排查。切勿使用相邻的 `nanokvm*`
导出目录暂存软件包；这些目录是 NFS 根文件系统。

## 配置

unit 文件和 exports 文件均为模板。安装前请将 `@NFS_SERVER@` 替换为 NFS 服务器地址，
将 `@DEVICE_ADDRESS@` 替换为 NanoKVM 设备地址。

在 NFS 服务器上：

```sh
install -d -m 0755 /srv/nfs/onekvm/deploy
sed 's/@DEVICE_ADDRESS@/<device-ip>/' onekvm-deploy.exports \
  > /etc/exports.d/onekvm-deploy.exports
exportfs -ra
```

在 NanoKVM 上，将 `mnt-onekvm-deploy.mount` 和 `mnt-onekvm-deploy.automount`
复制到设备后执行：

```sh
sed 's/@NFS_SERVER@/<nfs-server-ip>/' mnt-onekvm-deploy.mount \
  > /etc/systemd/system/mnt-onekvm-deploy.mount
install -m 0644 mnt-onekvm-deploy.automount /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now mnt-onekvm-deploy.automount
```
