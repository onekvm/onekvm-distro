# Command paths map to the existing OpenEmbedded actions.
COMMAND_TARGET_config/machine := _config-machine
COMMAND_TARGET_config/show := _config-show
COMMAND_TARGET_config/kernel := _config-kernel

.PHONY: _config-machine _config-show _config-kernel

_config-machine:
	@$(SHELL) $(REPO_DIR)/scripts/select-machine.sh $(ENV_FILE) '$(MACHINE)'
	@[ -z '$(BUILD_CONF_MACHINE)' ] || \
		printf '注意：%s 中的 machine = %s 优先于 .env。\n' '$(ONEKVM_BUILD_CONF)' '$(BUILD_CONF_MACHINE)'

_config-show: _selected-machine
	@printf '%s\n' \
		'ONEKVM_MACHINE=$(ONEKVM_MACHINE)' \
		'ONEKVM_BUILD_CONF=$(if $(ONEKVM_BUILD_CONF),$(ONEKVM_BUILD_CONF)$(if $(wildcard $(ONEKVM_BUILD_CONF)),, (not present)), (disabled))' \
		'ONEKVM_ROOT_VERITY=$(ONEKVM_ROOT_VERITY)' \
		'ONEKVM_EDITION=$(ONEKVM_EDITION)' \
		'ONEKVM_RELEASE_CHANNEL=$(ONEKVM_RELEASE_CHANNEL)' \
		'ONEKVM_COMPONENT_LOCAL_MIRROR=$(ONEKVM_COMPONENT_LOCAL_MIRROR)' \
		'ONEKVM_LOCAL_COMPONENT_LOCK=$(LOCAL_COMPONENT_LOCK)$(if $(wildcard $(LOCAL_COMPONENT_LOCK)),, (not present))' \
		'ONEKVM_RUST_TOOLCHAIN=$(ONEKVM_RUST_TOOLCHAIN)' \
		'ONEKVM_GO_TOOLCHAIN=$(ONEKVM_GO_TOOLCHAIN)' \
		'ONEKVM_NODE_TOOLCHAIN=$(ONEKVM_NODE_TOOLCHAIN)' \
		'ONEKVM_JOBS=$(ONEKVM_JOBS)' \
		'ONEKVM_BB_NUMBER_THREADS=$(ONEKVM_BB_NUMBER_THREADS)' \
		'ONEKVM_PARALLEL_MAKE_JOBS=$(ONEKVM_PARALLEL_MAKE_JOBS)' \
		'ONEKVM_ZSTD_THREADS=$(ONEKVM_ZSTD_THREADS)' \
		'ONEKVM_BB_PRESSURE_MAX_MEMORY=$(ONEKVM_BB_PRESSURE_MAX_MEMORY)' \
		'ONEKVM_RUST_CACHE=$(ONEKVM_RUST_CACHE)' \
		'ONEKVM_RUST_CACHE_SIZE=$(ONEKVM_RUST_CACHE_SIZE)' \
		'ONEKVM_SSTATE_MIRRORS=$(ONEKVM_SSTATE_MIRRORS)' \
		'ONEKVM_BB_HASHSERVE_UPSTREAM=$(ONEKVM_BB_HASHSERVE_UPSTREAM)' \
		'KAS_CONFIG=$(SELECTED_KAS)' \
		'KAS_BUILD_DIR=$(SELECTED_BUILD_DIR)' \
		'KERNEL_TARGETS=$(KERNEL_TARGETS)' \
		'IMAGE_KIND=$(or $(IMAGE_KIND),default)' \
		'IMAGE_KAS=$(IMAGE_KAS)' \
		'PACKAGE_SPEC=$(PACKAGE_SPEC)' \
		'EXTENSION_SPEC=$(EXTENSION_SPEC)' \
		'EXTENSION_TARGETS=$(EXTENSION_TARGETS)' \
		'FEED_ACTION=$(or $(FEED_ACTION),stage)'
	@sources=$$($(BUILD_CONFIG) debug '$(ONEKVM_BUILD_CONF)' '$(ONEKVM_MACHINE)' '$(OE_DIR)/worktrees' \
		"$${ONEKVM_DEBUG_WORKTREES:-}" --dry-run) || exit $$?; \
	[ -z "$$sources" ] || printf '%s\n' "$$sources" | \
		awk -F '|' '{ printf "DEBUG_SOURCE=%s %s %s\n", $$1, $$2, $$3 }'

_config-kernel: _selected-machine
	KAS_BUILD_DIR=$(SELECTED_BUILD_DIR) $(KAS) shell $(SELECTED_KAS) \
		-c '/bin/sh /repo/scripts/linux-menuconfig.sh $(ONEKVM_MACHINE)'
