# Command paths map to the existing OpenEmbedded actions.
COMMAND_TARGET_test/qemu := _test-qemu
COMMAND_TARGET_test/x86/boot := _test-x86-boot
COMMAND_TARGET_test/x86/ab := _test-x86-ab
COMMAND_TARGET_test/x86/smoke := _test-x86-smoke
COMMAND_TARGET_test/x86/basic := _test-x86-basic
COMMAND_TARGET_test/x86/edition := _test-x86-edition
COMMAND_TARGET_test/x86/security := _test-x86-security
COMMAND_TARGET_test/x86/storage := _test-x86-storage
COMMAND_TARGET_test/x86/power-cut := _test-x86-power-cut
COMMAND_TARGET_test/x86/cycles := _test-x86-cycles
COMMAND_TARGET_test/x86/build-paths := _test-x86-build-paths
COMMAND_TARGET_test/x86/runtime := _test-x86-runtime
COMMAND_TARGET_test/x86/evidence := _test-x86-evidence
COMMAND_TARGET_test/x86/all := _test-x86-all

.PHONY: _test-qemu _test-x86-boot _test-x86-ab _test-x86-smoke _test-x86-basic _test-x86-edition _test-x86-security _test-x86-storage _test-x86-power-cut _test-x86-cycles _test-x86-build-paths _test-x86-runtime _test-x86-evidence _test-x86-all

_test-qemu: _selected-machine
	@$(call require-kas,$(QEMU_CMD),qemu); \
	$(QEMU_CMD)

_test-x86-boot:
	$(KAS) shell $(KAS_X86) \
		-c '/repo/scripts/x86/cold-boot-test.sh $(OE_X86_BOOT_RUNS)'

_test-x86-ab:
	$(KAS) shell $(KAS_X86) \
		-c '/repo/scripts/x86/ab-test.sh'

_test-x86-smoke:
	$(KAS) shell $(KAS_X86) \
		-c '/repo/scripts/x86/cold-boot-test.sh $(OE_X86_SMOKE_BOOT_RUNS)'
	$(KAS) shell $(KAS_X86) \
		-c '/repo/scripts/x86/ab-test.sh'

_test-x86-basic: _test-x86-boot _test-x86-ab

_test-x86-edition:
	$(KAS) shell $(KAS_X86) \
		-c 'ONEKVM_EDITION=$(ONEKVM_EDITION) /repo/scripts/x86/edition-test.sh'

_test-x86-security:
	$(MAKE) ONEKVM_MACHINE=onekvm-qemux86-64 build package onekvm-extension-smoke onekvm-feed-metadata
	$(KAS) shell $(KAS_X86) \
		-c '/repo/scripts/x86/security-test.sh'

_test-x86-storage:
	$(KAS) shell $(KAS_X86) \
		-c '/repo/scripts/x86/storage-test.sh'

_test-x86-power-cut:
	$(KAS) shell $(KAS_X86) \
		-c '/repo/scripts/x86/power-cut-test.sh'

_test-x86-cycles:
	$(KAS) shell $(KAS_X86) \
		-c '/repo/scripts/x86/ab-cycle-test.sh $(OE_X86_AB_CYCLES)'

_test-x86-build-paths:
	$(KAS) shell $(KAS_X86) \
		-c '/repo/scripts/x86/build-repro-test.sh'

_test-x86-runtime: _test-x86-basic _test-x86-security _test-x86-storage \
	_test-x86-power-cut _test-x86-cycles

_test-x86-evidence:
	$(KAS) shell $(KAS_X86) -c 'bitbake package-index'
	OE_X86_BOOT_RUNS=$(OE_X86_BOOT_RUNS) OE_X86_AB_CYCLES=$(OE_X86_AB_CYCLES) \
		$(REPO_DIR)/scripts/x86/release-evidence.sh

_test-x86-all:
	$(MAKE) build image ONEKVM_MACHINE=onekvm-qemux86-64
	$(MAKE) test x86 build-paths
	$(MAKE) test x86 runtime
	$(MAKE) test x86 evidence
