# The C906/XTheadVector backend in GCC 15.3 cannot expand the boolean
# broadcast used by signal_catchpoint::insert_location (rvvmf32bi). Build
# the native debugger without autovectorization, as for less/set_attr_line.
CFLAGS:append:onekvm-nanokvm = " -fno-tree-vectorize"
CXXFLAGS:append:onekvm-nanokvm = " -fno-tree-vectorize"
