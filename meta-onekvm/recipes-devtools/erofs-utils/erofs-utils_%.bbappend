# EROFS roots: the image build and the on-device update precheck read them
# with these tools. Pin the codecs instead of relying on configure probing, so
# every compressor the kernel accepts can be written and read back.
PACKAGECONFIG = "lz4 zlib lzma zstd"
PACKAGECONFIG[lzma] = "--enable-lzma,--disable-lzma,xz"
PACKAGECONFIG[zstd] = "--with-libzstd,--without-libzstd,zstd"

# The device only needs dump.erofs to read files from a target root.
PACKAGES =+ "${PN}-dump"
FILES:${PN}-dump = "${bindir}/dump.erofs"
