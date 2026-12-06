# Core 迁移至系统 CA 期间保留的公共根证书

[English](README.md) | 简体中文

这四份公共根证书原样复制自 `webpki-roots` 1.0.10（`src/lib.rs`）中嵌入的 Mozilla IncludedCACertificateReportPEMCSV 数据。Core 此前通过 ureq 信任这些证书，但当前的 `ca-certificates` 20260601 软件包尚未收录它们。

通过系统 CA 软件包安装这些证书，可在 Core 切换至系统原生根证书时保留既有的公共信任锚，并与其他 TLS 客户端共享同一证书库。原有系统根证书全部保留。待上游 CA 软件包收录这些证书后，应移除这些补充文件，不要长期保留重复副本。

| 证书 | DER 证书 SHA-256 |
| --- | --- |
| SECOM TLS RSA Root CA 2024 | `1435f225c5d252d7a21948cc3ce62aecfa88001e3dd72d1cc3555100eb372f93` |
| SECOM TLS ECC Root CA 2024 | `6ab2ab75f51cb4f4f0156203fbf6f646232f514be059f62833308b82b4d72db1` |
| Telia EC TLS Root CA v3 | `098e08a91dbbf77478b96cceb89b1413a5da37b7c862606a955deb07179f4326` |
| Telia RSA TLS Root CA v3 | `d13db1294c45ebc6fc86c6bbf69fa29bdfe692dff7c713c243c7a956c6a2284c` |

打包与声明遵循 CA 软件包既有的证书数据许可协议。这些文件仅包含公共证书，不含任何私钥。
