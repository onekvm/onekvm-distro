//go:build cgo && !mmf_stub

package mmf

/*
#cgo LDFLAGS: -lkvm_mmf -lvenc -lstdc++
*/
import "C"
