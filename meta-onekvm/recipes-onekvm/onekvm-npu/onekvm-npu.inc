# Shared by onekvm-npu and its Plugin Marketplace package.
# Debug builds use ONEKVM_DEBUG_WORKTREES=onekvm-npu (externalsrc).
SRC_URI = "git://github.com/onekvm/onekvm-npu.git;protocol=https;branch=main"
SRCREV = "20d6d221566a0e2ce40231bb54a1130dd2ba017f"
LIC_FILES_CHKSUM = "file://LICENSE;md5=8a5a0a588995e3e2c2bfa68f5413df57 \
                    file://LICENSES/Apache-2.0.txt;md5=3b83ef96387f14655fc854ddc3c6bd57"

# The machine configuration names its NPU backends (cvi, ax, rknpu). Machines
# without one build neither the daemon nor NPU Runtime.
ONEKVM_NPU_BACKENDS ??= ""
