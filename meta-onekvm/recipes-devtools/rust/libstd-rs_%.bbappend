# The optional profiler crate supplies compiler-rt for instrumented Rust builds.
# Keeping it available does not instrument or change the standard libraries.
CARGO_FEATURES:append = " profiler"

# profiler_builtins compiles compiler-rt from a sibling of library/sysroot.
# The default ${S} mapping does not cover its C/C++ compilation directory.
DEBUG_PREFIX_MAP:append = " -ffile-prefix-map=${RUSTSRC}=${TARGET_DBGSRC_DIR}"
