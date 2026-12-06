# GCC 15.3 ICEs in riscv_vector::expand_vec_cmp while compiling psy.c
# at -O3 for -mcpu=thead-c906-nanokvm. The flag must follow -O3/-O2.
CFLAGS:append:onekvm-nanokvm = " -fno-tree-vectorize"
