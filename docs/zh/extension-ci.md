# 网络扩展升级验收

[English](../en/extension-ci.md) | 简体中文

每个用例使用独立控制面、一个一次性 OneKVM guest 和一个参考 peer。
Tailscale 使用 Headscale，NetBird 使用 NetBird 自建服务。用同一机型
和内核 ABI 的旧版、候选版 `.ipks` 测包升级，包中包含所需的客户端及
运行时依赖。候选扩展或客户端包至少有一个按 opkg 规则升级。

| 步骤 | 通过条件 |
| --- | --- |
| 安装基线包 | 扩展管理器安装成功，一次性密钥入网，扩展报告在线 |
| 检查流量 | 从 guest 已分配的隧道地址 ping 参考 peer 的隧道地址 |
| 安装候选包 | 扩展或客户端包版本前进，扩展保持启用，无需再次注册即恢复原地址和流量 |
| 重启 guest | boot ID 改变，再次检查扩展状态、原隧道地址和流量 |

## 启动临时控制面

`tools/extension-ci/control.sh` 需要 Docker 或 Podman、Python 3、jq、curl
和 OpenSSL。传入 runner 上 guest 和 peer 均可访问的 IPv4 地址及端口。
Headscale 启动本地 DERP 和 STUN，NetBird 启动内置 IdP、管理、信令及
中继服务。容器和数据库在测试命令退出时清除。

```sh
tools/extension-ci/control.sh headscale "$RUNNER_TEST_IP" 18851 ./run-tailscale-case
tools/extension-ci/control.sh netbird "$RUNNER_TEST_IP" 18852 ./run-netbird-case
```

用例命令从 `ONEKVM_CI_CONTROL_URL` 读控制面地址，从
`ONEKVM_CI_PEER_KEY_FILE` 读参考 peer 的一次性密钥。
Headscale 用例将 `ONEKVM_CI_CA_FILE` 加入测试 guest 和参考 peer 的信任库。
参考 peer 入网后，将其隧道 IPv4 地址传给升级脚本。NetBird 控制面使用
隔离测试网络内的 HTTP。各用例使用自己的密钥、数据库和快照，日志归档
只需版本、阶段结果与流量检查。

## 验证升级

用例命令准备一个干净的 OneKVM guest，启用已配置公钥和主机密钥校验的 SSH。
随后调用升级脚本。脚本通过扩展管理器安装、配置并发起入网，使用同一 guest
安装候选包和重启。参考 peer 在整个用例期间在线并回应隧道内 ICMP。

```sh
tools/extension-ci/upgrade.sh "$EXTENSION" "$GUEST_SSH_TARGET" \
    "$PEER_OVERLAY_IP" "$BASELINE_IPKS" "$CANDIDATE_IPKS"
```

入网密钥通过 `ONEKVM_CI_GUEST_KEY_FILE` 传给脚本。基线通信通过后清除
guest 中的密钥，测试客户端仅凭保留的状态重新连接。退出码和标准输出
可用作 CI 判定和归档。系统 RAUC 升级后重新入网可沿用同一控制面和 peer，
验收点为切槽后的扩展恢复及隧道通信。
