# Nano's C906 build does not enable GObject introspection. LIO file/block
# backstores do not need Gio; only optional tcmu-runner D-Bus discovery does.
FILESEXTRAPATHS:prepend := "${THISDIR}/files:"
SRC_URI:append:onekvm-nanokvm = " file://0001-make-tcmu-dbus-discovery-optional.patch"
RDEPENDS:${PN}:remove:onekvm-nanokvm = "python3-pygobject"
