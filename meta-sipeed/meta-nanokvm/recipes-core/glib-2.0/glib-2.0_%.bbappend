# The image leaves out the desktop MIME database (onekvm-image.inc). Drop the
# recommendation from GLib as well, or an opkg upgrade on the device installs
# it together with libxml2.
RRECOMMENDS:${PN}:remove:onekvm-nanokvm = "shared-mime-info"
