# Run before Wic or do_image_complete can consume the plain filesystem.
python __anonymous() {
    enabled = d.getVar("ONEKVM_ROOT_VERITY")
    if enabled not in ("0", "1"):
        bb.fatal("ONEKVM_ROOT_VERITY must be 0 or 1")
    if enabled == "1":
        for fmt in set(d.getVar("IMAGE_FSTYPES").split()) & {"squashfs", "erofs"}:
            task = "do_image_" + fmt
            d.appendVarFlag(task, "depends", " cryptsetup-native:do_populate_sysroot")
            d.appendVarFlag(task, "postfuncs", " onekvm_protect_root")
}

python onekvm_protect_root() {
    import os
    fmt = d.getVarFlag("do_" + d.getVar("BB_CURRENTTASK"), "imagetype")
    output = d.getVar("IMGDEPLOYDIR")
    image = os.path.join(output, d.getVar("IMAGE_NAME") + "." + fmt)
    metadata = os.path.join(output, d.getVar("IMAGE_LINK_NAME") + "." + fmt + ".verity")
    onekvm.verity.protect(image, metadata, int(d.getVar("ONEKVM_ROOT_SLOT_BYTES")))
}
