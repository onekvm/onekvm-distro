# Separate executables reduce command startup and peak RSS on the C906.
PACKAGECONFIG:remove:class-target:onekvm-nanokvm = "single-binary"
