# Command paths map to the existing OpenEmbedded actions.
COMMAND_TARGET_check/machine := _check-machine
COMMAND_TARGET_check/parse := _check-parse
COMMAND_TARGET_check/all := _check-all
COMMAND_TARGET_check/layers := _check-layers
COMMAND_TARGET_check/layers/distro := _check-layer-distro
COMMAND_TARGET_check/layers/bsp := _check-layer-bsp

CHECK_LAYER_DEPS := /work/meta-openembedded/meta-oe \
    /work/meta-openembedded/meta-python \
    /work/meta-openembedded/meta-networking \
    /work/meta-openembedded/meta-filesystems \
    /work/meta-openembedded/meta-multimedia /work/meta-rauc

.PHONY: _check-machine _check-parse _check-all _check-layers _check-layer-distro _check-layer-bsp

_check-machine: _selected-machine
	KAS_BUILD_DIR=$(SELECTED_BUILD_DIR) $(KAS) shell $(SELECTED_KAS) -c 'bitbake -p'

_check-parse:
	$(MAKE) check machine ONEKVM_MACHINE=onekvm-qemux86-64
	$(MAKE) check machine ONEKVM_MACHINE=onekvm-nanokvm

_check-all: _check-parse _check-layers

_check-layers: _check-layer-distro _check-layer-bsp

_check-layer-distro:
	ONEKVM_DISABLE_COMPONENTS=1 KAS_BUILD_DIR=/work/check-layer-onekvm $(KAS) shell $(KAS_CHECK_LAYER) \
		-c 'yocto-check-layer /repo/meta-onekvm --no-auto-dependency --dependency $(CHECK_LAYER_DEPS)'

_check-layer-bsp:
	ONEKVM_DISABLE_COMPONENTS=1 KAS_BUILD_DIR=/work/check-layer-bsp $(KAS) shell $(KAS_CHECK_LAYER) \
		-c 'yocto-check-layer /repo/meta-onekvm-bsp --no-auto-dependency --dependency $(CHECK_LAYER_DEPS) /repo/meta-onekvm'
