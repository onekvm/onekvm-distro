# Build ID shared by images, bundles and boot artifacts. BitBake does not
# accept Python functions in configuration files, so the distro inherits this
# class globally and sets ONEKVM_BUILD_ID from it.

def onekvm_build_id(d):
    channel = d.getVar("ONEKVM_RELEASE_CHANNEL")
    if channel == "preview":
        timestamp = d.getVar("ONEKVM_PREVIEW_TIMESTAMP")
        if not timestamp:
            # kas.sh supplies this value for normal builds. DATETIME keeps
            # direct BitBake image builds deterministic for one parse.
            timestamp = d.getVar("DATETIME") or ""
            if len(timestamp) == 14 and timestamp.isdigit():
                timestamp = timestamp[:8] + "T" + timestamp[8:] + "Z"
        return "%s-preview-%s-%s" % (d.getVar("DISTRO_VERSION"), timestamp,
                                     d.getVar("MACHINE"))
    return "%s-%s-r%s" % (d.getVar("DISTRO_VERSION"), d.getVar("MACHINE"),
                           d.getVar("ONEKVM_BUILD_REVISION"))

# DATE and TIME are expanded once per parse, so a DATETIME dependency would
# make every task that records the build ID non-deterministic.
onekvm_build_id[vardepsexclude] = "DATETIME"
