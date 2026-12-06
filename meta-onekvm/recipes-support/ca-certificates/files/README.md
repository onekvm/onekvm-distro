# Public roots retained during Core's system CA transition

English | [简体中文](README.zh-CN.md)

These four public root certificates are copied verbatim from the Mozilla
IncludedCACertificateReportPEMCSV data embedded in `webpki-roots` 1.0.10
(`src/lib.rs`). Core previously trusted them through ureq. They are absent from
the current `ca-certificates` 20260601 package.

Install them through the system CA package so changing Core to native roots
preserves its existing public trust anchors and shares the same store as other
TLS clients. Existing system roots are retained. Remove these supplements when
the upstream CA package includes them; do not keep duplicate copies indefinitely.

| Certificate | SHA-256 of DER certificate |
| --- | --- |
| SECOM TLS RSA Root CA 2024 | `1435f225c5d252d7a21948cc3ce62aecfa88001e3dd72d1cc3555100eb372f93` |
| SECOM TLS ECC Root CA 2024 | `6ab2ab75f51cb4f4f0156203fbf6f646232f514be059f62833308b82b4d72db1` |
| Telia EC TLS Root CA v3 | `098e08a91dbbf77478b96cceb89b1413a5da37b7c862606a955deb07179f4326` |
| Telia RSA TLS Root CA v3 | `d13db1294c45ebc6fc86c6bbf69fa29bdfe692dff7c713c243c7a956c6a2284c` |

The packaging and notice follow the CA package's existing certificate-data
licensing. The files contain public certificates and no private keys.
