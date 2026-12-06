SUMMARY = "OneKVM NFS development root"
DESCRIPTION = "Writable root filesystem for OneKVM NFS boot testing"
LICENSE = "MIT"
PR = "r1"

require onekvm-image-common.inc

IMAGE_INSTALL:append = " iproute2"
IMAGE_FSTYPES = "tar.zst"
