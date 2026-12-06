# Build target Go recipes with the official Go release (onekvm-go-modern-native)
# instead of OE's go-cross and go-runtime, which every machine compiles from
# source whenever their signatures change. The official toolchain builds the
# standard library for the target on demand, so programs link the Go runtime
# statically instead of go-runtime's shared libstd.so (GO_DYNLINK on arm and
# aarch64).
#
# Inherited globally. go.bbclass is inherited after this class and sets these
# variables, so they are replaced once the recipe is parsed. ONEKVM_GO_TOOLCHAIN
# = "source" keeps OE's toolchain for every recipe; a single recipe that needs
# it sets ONEKVM_GO_OE_TOOLCHAIN = "1".
python () {
    toolchain = d.getVar('ONEKVM_GO_TOOLCHAIN')
    if toolchain not in ('prebuilt', 'source'):
        bb.fatal('ONEKVM_GO_TOOLCHAIN must be prebuilt or source, not %r' % toolchain)
    if (toolchain == 'source'
            or not bb.data.inherits_class('go', d)
            or d.getVar('CLASSOVERRIDE') != 'class-target'
            or d.getVar('ONEKVM_GO_OE_TOOLCHAIN') == '1'):
        return
    d.setVar('DEPENDS_GOLANG:class-target', 'onekvm-go-modern-native')
    d.setVar('GO', '${STAGING_BINDIR_NATIVE}/go')
    d.setVar('GOROOT', '${STAGING_LIBDIR_NATIVE}/go')
    d.setVar('GOTOOLDIR', '${GOROOT}/pkg/tool/${BUILD_GOTUPLE}')
    d.setVar('GOTOOLCHAIN', 'local')
    d.setVarFlag('GOTOOLCHAIN', 'export', '1')
    for name in ('GO_LINKSHARED', 'GO_RPATH', 'GO_RPATH_LINK'):
        d.setVar(name, '')
}
