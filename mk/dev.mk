# Command paths map to the existing OpenEmbedded actions.
COMMAND_TARGET_dev/shell := _dev-shell
COMMAND_TARGET_dev/repo/create := _dev-repo-create
COMMAND_TARGET_dev/repo/list := _dev-repo-list
COMMAND_TARGET_dev/repo/reset := _dev-repo-reset
COMMAND_TARGET_dev/prune-debug-builds := _dev-prune-debug-builds

.PHONY: _dev-shell _dev-repo-create _dev-repo-list _dev-repo-reset _dev-prune-debug-builds

_dev-shell: _selected-machine
	KAS_BUILD_DIR=$(SELECTED_BUILD_DIR) $(KAS) shell $(SELECTED_KAS)

_dev-prune-debug-builds: _selected-machine
	KAS_BUILD_DIR=$(SELECTED_BUILD_DIR) $(KAS) --prune-debug-builds $(if $(filter-out 0,$(DRY_RUN)),--dry-run)

_dev-repo-create: _selected-machine
	@ONEKVM_REPO_DIR='$(REPO_DIR)' \
		ONEKVM_ENV_FILE='$(ENV_FILE)' \
		ONEKVM_OE_DIR='$(OE_DIR)' \
		ONEKVM_KAS='$(KAS)' \
		ONEKVM_KAS_CONFIG='$(SELECTED_KAS)' \
		ONEKVM_KAS_BUILD_DIR='$(SELECTED_BUILD_DIR)' \
		ONEKVM_COMPONENT_TARGETS='$(or $(RECIPE),virtual/kernel)' \
		ONEKVM_DEV_RECIPE='$(or $(RECIPE),virtual/kernel)' \
		ONEKVM_DEV_DIR='$(DIR)' \
		$(SHELL) $(REPO_DIR)/scripts/dev-repo.sh create

_dev-repo-list:
	@ONEKVM_REPO_DIR='$(REPO_DIR)' \
		ONEKVM_ENV_FILE='$(ENV_FILE)' \
		ONEKVM_OE_DIR='$(OE_DIR)' \
		$(SHELL) $(REPO_DIR)/scripts/dev-repo.sh list

_dev-repo-reset:
	@ONEKVM_REPO_DIR='$(REPO_DIR)' \
		ONEKVM_ENV_FILE='$(ENV_FILE)' \
		ONEKVM_OE_DIR='$(OE_DIR)' \
		ONEKVM_DEV_RECIPE='$(or $(RECIPE),virtual/kernel)' \
		$(SHELL) $(REPO_DIR)/scripts/dev-repo.sh reset
