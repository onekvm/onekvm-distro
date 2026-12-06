# Command paths map to the existing OpenEmbedded actions.
COMMAND_TARGET_workspace/setup := _workspace-setup
# make setup is the first-run shortcut for make workspace setup.
COMMAND_TARGET_setup := _workspace-setup
COMMAND_TARGET_workspace/usage := _workspace-usage
COMMAND_TARGET_workspace/clean := _workspace-clean

.PHONY: _workspace-setup _workspace-usage _workspace-clean

# MACHINE= also saves the machine as the default, as make config machine does.
# Without any chosen machine, a terminal session asks for one first.
_workspace-setup: $(if $(MACHINE),_config-machine)
	@machine='$(or $(MACHINE),$(ONEKVM_MACHINE))'; \
	if [ -z '$(MACHINE)$(ONEKVM_MACHINE_CHOSEN)' ]; then \
		if [ -t 0 ] && [ -t 1 ]; then \
			$(SHELL) $(REPO_DIR)/scripts/select-machine.sh '$(ENV_FILE)' || exit $$?; \
			machine=$$(sed -n 's/^ONEKVM_MACHINE=//p' '$(ENV_FILE)' | tail -n 1); \
		else \
			printf '未选择机型，按默认 %s 准备；用 MACHINE=<机型> 指定并保存。\n' "$$machine"; \
		fi; \
	fi; \
	$(REPO_DIR)/scripts/init-all.sh '$(WORKSPACE)' "$$machine"

_workspace-usage:
	@if [ -d "$(OE_DIR)" ]; then \
		du -x -h --max-depth=1 "$(OE_DIR)" | sort -h; \
	else \
		printf '%s\n' '$(OE_DIR) does not exist'; \
	fi


_workspace-clean:
	$(KAS) clean $(KAS_X86)
