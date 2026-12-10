# Per-recipe values of debug and development builds that change with the
# source, such as the build number appended to PR. scripts/kas.sh writes them
# to the file named by ONEKVM_DEBUG_REVISION_FILE instead of local.conf: a
# changed local.conf makes BitBake parse every recipe again and keep another
# copy of its parse cache, while a changed file only reparses its recipe.
#
# The file holds KEY=VALUE lines:
#   PR_SUFFIX             appended to PR
#   DEBUG_BUILD_ID        ONEKVM_DEBUG_BUILD_ID, selects the externalsrc build directory
#   DEBUG_SOURCE_PATH     host worktree path, recorded for cache pruning
#   DEBUG_SOURCE_PARENT_ID  host parent directory's device and inode
#   DEBUG_NON_GIT_TREE    source tree checksum for directories without Git metadata
#   EXTENSION_SOURCE_REV  ONEKVM_EXTENSION_SOURCE_REV
#   AX620E_KERNEL_REV     ONEKVM_AX620E_KERNEL_REV, the AX620E kernel release
#                         suffix; only the kernel recipe reads it while parsing
python () {
    from pathlib import Path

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
            # If a pruned worktree is recreated at the same path, its old
            # task stamps cannot stand in for the removed configure outputs.
            stamp = Path(d.getVar('TOPDIR')) / '.onekvm-pruned-debug-builds' / value
            bb.parse.mark_dependency(d, str(stamp))
            try:
                d.setVar('ONEKVM_DEBUG_CACHE_EPOCH', stamp.read_text())
            except FileNotFoundError:
                pass
            d.appendVarFlag('do_configure', 'vardeps',
                            ' ONEKVM_DEBUG_BUILD_ID ONEKVM_DEBUG_CACHE_EPOCH')
        elif key == 'DEBUG_SOURCE_PATH' and separator:
            d.setVar('ONEKVM_DEBUG_SOURCE_PATH', value)
            d.appendVarFlag('do_configure', 'postfuncs', ' onekvm_debug_record_source')
            d.appendVarFlag('do_compile', 'postfuncs', ' onekvm_debug_record_source')
        elif key == 'DEBUG_SOURCE_PARENT_ID' and separator:
            d.setVar('ONEKVM_DEBUG_SOURCE_PARENT_ID', value)
        elif key == 'DEBUG_NON_GIT_TREE' and separator:
            # Copied sources can change without acquiring newer mtimes.
            d.setVar('ONEKVM_DEBUG_NON_GIT_TREE', value)
            d.appendVarFlag('do_configure', 'vardeps', ' ONEKVM_DEBUG_NON_GIT_TREE')
            d.appendVarFlag('do_configure', 'cleandirs', ' ${B}')
        elif key == 'EXTENSION_SOURCE_REV' and separator:
            d.setVar('ONEKVM_EXTENSION_SOURCE_REV', value)
        elif key == 'AX620E_KERNEL_REV' and separator:
            d.setVar('ONEKVM_AX620E_KERNEL_REV', value)
        elif line:
            bb.fatal('unknown debug revision setting in %s: %s' % (path, line))
}

python onekvm_debug_record_source () {
    import os
    from pathlib import Path

    source = Path(d.getVar('B')) / '.onekvm-debug-source'
    source.parent.mkdir(parents=True, exist_ok=True)
    parent_id = d.getVar('ONEKVM_DEBUG_SOURCE_PARENT_ID') or ''
    source.write_bytes(os.fsencode(d.getVar('ONEKVM_DEBUG_SOURCE_PATH')) + b'\n' +
                       parent_id.encode('ascii') + b'\n')
}
