# AX620E boards use the same Hantro V4L2 Request decoder.
PACKAGECONFIG:ax620e = "v4l2codecs"
FILESEXTRAPATHS:prepend:ax620e := "${THISDIR}/files:"
SRC_URI:append:ax620e = " file://0001-v4l2codecs-cacheable-mmap.patch"
