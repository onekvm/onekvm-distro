# GCC 15.3's C906/XTheadVector backend crashes while expanding the vector
# boolean broadcast in less 692's set_attr_line (expand_vec_cmp, rvvmf32bi).
# Keep less scalar on NanoKVM until that backend path supports the mask mode.
CFLAGS:append:onekvm-nanokvm = " -fno-tree-vectorize"
