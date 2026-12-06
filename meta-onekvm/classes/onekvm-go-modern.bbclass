# onekvm-go-toolchain now applies this to every target Go recipe; recipes that
# still inherit this class keep working unchanged.
DEPENDS_GOLANG:class-target = "onekvm-go-modern-native"
GO = "${STAGING_BINDIR_NATIVE}/go"
GOROOT = "${STAGING_LIBDIR_NATIVE}/go"
GOTOOLDIR = "${GOROOT}/pkg/tool/${BUILD_GOTUPLE}"
GOTOOLCHAIN = "local"
export GOTOOLCHAIN
