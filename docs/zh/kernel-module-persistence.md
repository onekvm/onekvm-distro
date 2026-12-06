# 可选内核模块持久化

[English](../en/kernel-module-persistence.md) | 简体中文

支持内核 magic 的镜像额外按构建身份隔离 `updates/`，播种时检查包控制记录的 magic，
防止同 release 的旧模块重新挂载。metadata 和升级规则见
[镜像与内核模块身份](kernel-module-identity.md)。

`onekvm-persistence-modules.service` 在持久化和当前启动的暂存包安装完成后、
`onekvm-pre.target` / Core 之前执行，负责绑定当前槽位的可选模块目录到
`/usr/lib/modules/<release>/updates`，校验依赖索引，再重新应用静态模块加载配置。
早期 `systemd-modules-load.service` 可能尚未看到更新后的模块树，不能把它已经退出
当作后续模块均已加载。OLED 的单独加载服务也等待这一准备步骤。

脚本从镜像基线和当前槽位的 opkg 清单中收集模块路径。同一路径只处理一次；仍优先
使用只读根中的镜像模块，目标内容不同时才复制。清单去重不改变原有的模块来源策略。

依赖索引缓存位于模块目录中的 `.onekvm-depmod-state`，与索引共享根 overlay 生命周期。
以下变化会触发完整 `depmod`：

- 内核 release、镜像 build ID 或启动槽位变化。
- 模块新增、删除、替换，包含 `updates` 之外的模块及压缩模块。
- 索引被替换、缺失，或缓存尚未建立。

模块状态包含路径、大小和纳秒精度的 mtime/ctime。因此复制时保留 mtime，或以相同
大小替换文件，仍会使缓存失效。状态比较在 `/run/onekvm` 中完成；无变化时不重写
持久缓存，也不执行 `depmod`。

只有 `depmod` 成功后才原子发布新缓存。发布时保留执行前采集的模块状态，避免把
并发安装过程中、尚未被索引的新模块记为已处理；后续执行会再次发现变化。目录已
绑定时不重复挂载或重新播种模块，但仍检查全树及依赖索引，缺失索引可以由重复执行
修复。启动单元与按需模块服务通过 `/run/onekvm/persistence-modules.lock` 串行执行
准备过程，避免重复生成索引；运行期间安装模块仍应由包安装流程调用 `depmod`。

本地行为检查：

```sh
python3 -m unittest discover -s scripts/tests -p test_persistence_modules.py -v
```

实机性能验证须区分首次建立缓存和后续缓存命中，登录、视频会话及采集命令应安排在
启动任务完成之后。
