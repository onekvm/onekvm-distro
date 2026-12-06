IMAGE_KINDS := sd nfs bootstrap-plain kernel-update emmc
$(foreach kind,$(IMAGE_KINDS),$(eval COMMAND_TARGET_build/image/$(kind) := _build-image))
COMMAND_TARGET_build/image/default := _build-image
COMMAND_TARGET_build/image/stage := _stage-install-image
COMMAND_TARGET_build/image/publish := _publish-install-image

# Command paths map to the existing OpenEmbedded actions.
# `build all` builds the default image on every machine, like `build image`.
COMMAND_TARGET_build/all := _build-image
COMMAND_TARGET_build/kernel := _build-kernel
COMMAND_TARGET_build/firmware := _build-firmware
COMMAND_TARGET_build/image := _build-image
COMMAND_TARGET_build/package := _build-package
COMMAND_TARGET_build/extension := _build-extension
COMMAND_TARGET_build/core-release := _build-core-release

# Build the IPKs, then clear each target's work directory as a full build
# would; package_write_ipk alone never runs rm_work. Recipes in
# RM_WORK_EXCLUDE, such as debug worktrees and kernels, keep theirs.
bitbake-ipk = bitbake -c package_write_ipk $(1) $(addsuffix :do_rm_work,$(1))

.PHONY: _build-kernel _build-firmware _build-image _build-package _build-extension _build-core-release

_build-kernel: _selected-machine
	KAS_BUILD_DIR=$(SELECTED_BUILD_DIR) $(KAS) shell $(SELECTED_KAS) \
		-c 'bitbake $(KERNEL_TARGETS)'

_build-firmware: _selected-machine
	@$(call require-kas,$(FIRMWARE_KAS),firmware); \
	KAS_BUILD_DIR=$(SELECTED_BUILD_DIR) $(KAS) build $(FIRMWARE_KAS)

_build-image: _selected-machine
	@$(call require-kas,$(IMAGE_KAS),image$(if $(IMAGE_KIND), $(IMAGE_KIND))); \
	KAS_BUILD_DIR=$(SELECTED_BUILD_DIR) $(KAS) build $(IMAGE_KAS)

export IMAGE_FILE IMAGE_PROFILE IMAGE_RELEASE_DIR IMAGE_COMPRESSION
export IMAGE_SIGNING_KEY IMAGE_SIGNING_CERT IMAGE_RELEASE_REPO IMAGE_RELEASE_TAG
export IMAGE_PUBLISHER_TRUST
.PHONY: _stage-install-image _publish-install-image
stage-install-image = python3 "$(REPO_DIR)/scripts/stage-install-image.py" \
	--machine "$(ONEKVM_MACHINE)" --profile "$${IMAGE_PROFILE:?set IMAGE_PROFILE}" \
	--image "$${IMAGE_FILE:?set IMAGE_FILE}" --output "$${IMAGE_RELEASE_DIR:?set IMAGE_RELEASE_DIR}" \
	--compression "$${IMAGE_COMPRESSION:-raw}" \
	--key "$${IMAGE_SIGNING_KEY:?set IMAGE_SIGNING_KEY}" --cert "$${IMAGE_SIGNING_CERT:?set IMAGE_SIGNING_CERT}"

_stage-install-image: _selected-machine
	$(stage-install-image)

_publish-install-image: _selected-machine
	$(stage-install-image) --trust "$${IMAGE_PUBLISHER_TRUST:?set IMAGE_PUBLISHER_TRUST}" \
		--release-repo "$${IMAGE_RELEASE_REPO:?set IMAGE_RELEASE_REPO}" \
		--release-tag "$${IMAGE_RELEASE_TAG:?set IMAGE_RELEASE_TAG}"

_build-package: _selected-machine
	@if [ -z "$(PACKAGE_SPEC)" ]; then \
		printf 'usage: make build package <name> [...]\n' >&2; \
		exit 2; \
	fi
	ONEKVM_COMPONENT_TARGETS='$(PACKAGE_TARGETS)' KAS_BUILD_DIR=$(SELECTED_BUILD_DIR) $(KAS) shell $(SELECTED_KAS) \
		-c '$(call bitbake-ipk,$(PACKAGE_TARGETS))'

_build-extension: _selected-machine
	@if [ -z "$(EXTENSION_SPEC)" ]; then \
		printf 'usage: make build extension <id> [...]\nknown: %s host\n' '$(EXTENSION_KEYS)' >&2; \
		exit 2; \
	fi
	ONEKVM_COMPONENT_TARGETS='$(EXTENSION_TARGETS)' KAS_BUILD_DIR=$(SELECTED_BUILD_DIR) $(KAS) shell $(SELECTED_KAS) \
		-c '$(call bitbake-ipk,$(EXTENSION_TARGETS))'

# Stage a public archive for the selected Core build's architecture and ABI.
CORE_BINARIES_INC := meta-onekvm/recipes-onekvm/onekvm-core/onekvm-core-binaries.inc
export ONEKVM_CORE_PREVIEW_TIMESTAMP

_build-core-release: _selected-machine
	@timestamp=$${ONEKVM_CORE_PREVIEW_TIMESTAMP:-$$(date -u +%Y%m%dT%H%M%SZ)}; \
		[ "$${#timestamp}" -eq 16 ] && printf '%s\n' "$$timestamp" | grep -Eq '^[0-9]{8}T[0-9]{6}Z$$' || { \
			echo 'ONEKVM_CORE_PREVIEW_TIMESTAMP must use YYYYMMDDTHHMMSSZ' >&2; exit 2; \
		}; \
		KAS_BUILD_DIR=$(SELECTED_BUILD_DIR) $(KAS) shell $(SELECTED_KAS) \
		-c 'bitbake -c core_release onekvm-core && \
			name=$$(bitbake-getvar -r onekvm-core --value ONEKVM_CORE_BIN_NAME) && \
			release=$$(bitbake-getvar -r onekvm-core --value ONEKVM_CORE_RELEASE_DIR) && \
			downloads=$$(bitbake-getvar --value DL_DIR) && \
			python3 /repo/scripts/core-release-record.py "$$release" "$$name" /repo/$(CORE_BINARIES_INC) '"$$timestamp"' --downloads "$$downloads"'
