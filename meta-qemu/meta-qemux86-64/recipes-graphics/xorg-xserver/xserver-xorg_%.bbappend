# The session owns the X servers and binds the VT for modesetting.
PACKAGECONFIG:append:onekvm-qemux86-64 = " xvfb"
PACKAGECONFIG:remove:onekvm-qemux86-64 = "systemd-logind"
