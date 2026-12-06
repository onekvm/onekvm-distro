# Nanokvm only. PicoKVM / ARM musl stays distro -O2.
# Do not copy CoreMark unroll flags into libc.
FULL_OPTIMIZATION:onekvm-nanokvm = "-O3 ${DEBUG_LEVELFLAG}"
