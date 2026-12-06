PV = "2.7.8"
SRC_URI[sha256sum] = "c070d1d2440b5a6fca6c2c68645c98cd492116ac36ef4f0946177115532c8e36"
# Session-buffer lifetime validation and cross-test guards are upstream.
SRC_URI:remove = "file://CVE-2026-40215.patch file://0001-tests-skip-test-execution-when-cross-compiling.patch"
