# Drop ICU so the binary fits the 193 MB SG2002 better.
PACKAGECONFIG:remove:onekvm-nanokvm = "icu"
