# OBEX file transfer is not a OneKVM feature. obexd pulls libical, which
# pulls ICU into the read-only root.
PACKAGECONFIG:remove = "obex-profiles"
