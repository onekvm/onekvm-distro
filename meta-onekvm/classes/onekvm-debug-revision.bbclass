# Per-recipe values of debug and development builds that change with the
# source, such as the build number appended to PR. scripts/kas.sh writes them
# to the file named by ONEKVM_DEBUG_REVISION_FILE instead of local.conf: a
# changed local.conf makes BitBake parse every recipe again and keep another
# copy of its parse cache, while a changed file only reparses its recipe.
#
# The file holds KEY=VALUE lines:
#   PR_SUFFIX             appended to PR
#   DEBUG_BUILD_ID        ONEKVM_DEBUG_BUILD_ID, selects the externalsrc build directory
#   EXTENSION_SOURCE_REV  ONEKVM_EXTENSION_SOURCE_REV
#   AX620E_KERNEL_REV     ONEKVM_AX620E_KERNEL_REV, the AX620E kernel release
#                         suffix; only the kernel recipe reads it while parsing
python () {
    path = d.getVar('ONEKVM_DEBUG_REVISION_FILE')
    if not path:
        return
    bb.parse.mark_dependency(d, path)
    try:
        with open(path) as revision:
            lines = revision.read().splitlines()
    except OSError as error:
        bb.fatal('cannot read debug revision %s: %s' % (path, error))
    for line in lines:
        key, separator, value = line.partition('=')
        if key == 'PR_SUFFIX' and separator:
            d.setVar('PR:append', value)
        elif key == 'DEBUG_BUILD_ID' and separator:
            d.setVar('ONEKVM_DEBUG_BUILD_ID', value)
            d.appendVarFlag('do_configure', 'vardeps', ' ONEKVM_DEBUG_BUILD_ID')
        elif key == 'EXTENSION_SOURCE_REV' and separator:
            d.setVar('ONEKVM_EXTENSION_SOURCE_REV', value)
        elif key == 'AX620E_KERNEL_REV' and separator:
            d.setVar('ONEKVM_AX620E_KERNEL_REV', value)
        elif line:
            bb.fatal('unknown debug revision setting in %s: %s' % (path, line))
}
