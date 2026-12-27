# Command paths map to the existing OpenEmbedded actions.
COMMAND_TARGET_test/qemu := _test-qemu
COMMAND_TARGET_test/extension-policy := _test-extension-policy
COMMAND_TARGET_test/x86/boot := _test-x86-boot
COMMAND_TARGET_test/x86/ab := _test-x86-ab
COMMAND_TARGET_test/x86/smoke := _test-x86-smoke
COMMAND_TARGET_test/x86/basic := _test-x86-basic
COMMAND_TARGET_test/x86/edition := _test-x86-edition
COMMAND_TARGET_test/x86/security := _test-x86-security
COMMAND_TARGET_test/x86/storage := _test-x86-storage
COMMAND_TARGET_test/x86/video := _test-x86-video
COMMAND_TARGET_test/x86/power-cut := _test-x86-power-cut
COMMAND_TARGET_test/x86/cycles := _test-x86-cycles
COMMAND_TARGET_test/x86/build-paths := _test-x86-build-paths
COMMAND_TARGET_test/x86/runtime := _test-x86-runtime
COMMAND_TARGET_test/x86/evidence := _test-x86-evidence
COMMAND_TARGET_test/x86/all := _test-x86-all

X86_TEST_BUILD_DIR := $(MACHINE_BUILD_DIR_onekvm-qemux86-64)
X86_TEST_SHELL = KAS_BUILD_DIR=$(X86_TEST_BUILD_DIR) $(KAS) shell $(KAS_X86)

.PHONY: _test-extension-policy _test-qemu _test-x86-boot _test-x86-ab _test-x86-smoke _test-x86-basic _test-x86-edition _test-x86-security _test-x86-storage _test-x86-power-cut _test-x86-cycles _test-x86-build-paths _test-x86-runtime _test-x86-evidence _test-x86-all

_test-extension-policy:
	@set -eu; \
	sources=$$($(BUILD_CONFIG) debug '$(ONEKVM_BUILD_CONF)' '$(ONEKVM_MACHINE)' '$(OE_DIR)/worktrees' \
		"$${ONEKVM_DEBUG_WORKTREES:-}" --dry-run); \
	host=$$(printf '%s\n' "$$sources" | awk -F '|' '$$1 == "onekvm-extension-host" { print $$3 }'); \
	devkit=$$(printf '%s\n' "$$sources" | awk -F '|' '$$1 == "onekvm-extension-devkit" { print $$3 }'); \
	if [ ! -d "$$host" ] || [ ! -d "$$devkit" ]; then \
		printf '%s\n' 'Select existing onekvm-extension-host and onekvm-extension-devkit debug worktrees in build.conf or ONEKVM_DEBUG_WORKTREES.' >&2; exit 2; \
	fi; \
	ONEKVM_POLICY_HOST_SOURCE="$$host" ONEKVM_POLICY_DEVKIT_SOURCE="$$devkit" \
		python3 -B '$(REPO_DIR)/scripts/tests/extension_policy_tests.py' -v

_test-qemu: _selected-machine
	@$(call require-kas,$(QEMU_CMD),qemu); \
	$(QEMU_CMD)

_test-x86-boot:
	$(X86_TEST_SHELL) \
		-c 'KAS_BUILD_DIR=$(X86_TEST_BUILD_DIR) /repo/scripts/x86/cold-boot-test.sh $(OE_X86_BOOT_RUNS)'

_test-x86-ab:
	$(X86_TEST_SHELL) \
		-c 'KAS_BUILD_DIR=$(X86_TEST_BUILD_DIR) /repo/scripts/x86/ab-test.sh'

_test-x86-smoke:
	$(X86_TEST_SHELL) \
		-c 'KAS_BUILD_DIR=$(X86_TEST_BUILD_DIR) /repo/scripts/x86/cold-boot-test.sh $(OE_X86_SMOKE_BOOT_RUNS)'
	$(X86_TEST_SHELL) \
		-c 'KAS_BUILD_DIR=$(X86_TEST_BUILD_DIR) /repo/scripts/x86/ab-test.sh'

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

# kas needs explicit values for the guest test. Decode the samples from this
# invocation only, after the container has released its build lock.
export ONEKVM_TEST_RESULTS_DIR
video-quote = '$(subst ','"'"',$(1))'
video-vars := ONEKVM_TEST_RESULTS_DIR DEPLOY_DIR_IMAGE DEPLOY_DIR_IPK
video-env = $(foreach var,$(video-vars),$(if $($(var)),$(var)=$(call video-quote,$($(var)))))
video-command = KAS_BUILD_DIR=$(X86_TEST_BUILD_DIR) ONEKVM_X86_ATTEMPT=$(VIDEO_ATTEMPT) \
	$(video-env) /repo/scripts/x86/video-test.sh

.PHONY: _test-x86-video
_test-x86-video:
	$(eval override VIDEO_ATTEMPT := $(shell date -u +%Y%m%dT%H%M%SZ-%N))
	ONEKVM_MACHINE=onekvm-qemux86-64 $(X86_TEST_SHELL) -c $(call video-quote,$(video-command))
	python3 -B '$(REPO_DIR)/scripts/x86/video-decode.py' '$(VIDEO_ATTEMPT)'

_test-x86-power-cut:
	$(X86_TEST_SHELL) \
		-c 'KAS_BUILD_DIR=$(X86_TEST_BUILD_DIR) /repo/scripts/x86/power-cut-test.sh'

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
