# OneKVM distribution layer

English | [简体中文](README.zh-CN.md)

`meta-onekvm` contains the OneKVM distribution policy, common images,
services, applications, and extension recipes. Shared board policy stays in
`meta-onekvm-bsp`. Each machine adds its own `meta-<vendor>/meta-<machine>` layer.

## Dependencies

This layer depends on OE-Core, meta-oe, meta-python, meta-networking,
meta-filesystems, and meta-rauc. The tested revisions are pinned in
`kas/base.yml` at the repository root.

## Package upgrades

`onekvm-systemd-upgrade.bbclass` keeps a package's systemd units running while
opkg upgrades it. oe-core's prerm stops them, which also stops every unit that
requires them, and nothing starts those again until the next boot. The
postinst still applies enable or preset, and restarts "enable" packages'
units. A package installed before this class still runs its old prerm on its
first upgrade, so check that DNS, time sync and Core are running afterwards.

## Patches and maintenance

Send patches as pull requests to <https://github.com/onekvm/onekvm-distro>.
Report layer issues through the same repository.

Maintainer: lowtech-guy <223006751+lowtech-guy@users.noreply.github.com>
