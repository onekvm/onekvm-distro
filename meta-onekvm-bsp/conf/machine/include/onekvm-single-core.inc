# Machine group for single-core products. Boot work the first Web login does
# not need waits until OneKVM is up and then uses only idle CPU time
# (docs/en/nanokvm-early-boot.md).
MACHINEOVERRIDES =. "onekvm-single-core:"
