# Where the source repositories live; a linked worktree under .oe uses its
# main checkout's workspace. Expanded only when a command needs it.
WORKSPACE ?= $(shell $(REPO_DIR)/scripts/build-config.sh workspace)
OE_DIR ?= $(REPO_DIR)/.oe
ENV_FILE ?= $(REPO_DIR)/.env

-include $(ENV_FILE)

# Machine and build settings and debug sources; see build.conf.example. The
# file replaces .env values; the command line and the environment replace the
# file's. ONEKVM_BUILD_CONF= skips it. CONF=<file> on the command line is the
# short form. Relative paths are taken from the directory make runs in, so
# kas.sh sees the same file.
ifeq ($(origin CONF),command line)
override ONEKVM_BUILD_CONF := $(CONF)
endif
ONEKVM_BUILD_CONF ?= $(REPO_DIR)/build.conf
override ONEKVM_BUILD_CONF := $(if $(ONEKVM_BUILD_CONF),$(abspath $(ONEKVM_BUILD_CONF)))
BUILD_CONFIG := $(REPO_DIR)/scripts/build-config.sh
# Variables still unset or set only by .env.
build-conf-may-set = $(filter undefined file,$(origin $(1)))

BUILD_CONF_MACHINE := $(shell $(BUILD_CONFIG) machine '$(ONEKVM_BUILD_CONF)' || echo BUILD_CONF_ERROR)
ifneq ($(filter BUILD_CONF_ERROR,$(BUILD_CONF_MACHINE)),)
$(error invalid build configuration $(ONEKVM_BUILD_CONF))
endif
ifneq ($(and $(BUILD_CONF_MACHINE),$(call build-conf-may-set,ONEKVM_MACHINE)),)
ONEKVM_MACHINE := $(BUILD_CONF_MACHINE)
endif
# Empty until .env, build.conf, the environment or the command line names one.
ONEKVM_MACHINE_CHOSEN := $(if $(ONEKVM_MACHINE),yes)
ONEKVM_MACHINE ?= onekvm-nanokvm

BUILD_CONF_VALUES := $(shell $(BUILD_CONFIG) values '$(ONEKVM_BUILD_CONF)' '$(ONEKVM_MACHINE)' || echo BUILD_CONF_ERROR)
ifneq ($(filter BUILD_CONF_ERROR,$(BUILD_CONF_VALUES)),)
$(error invalid build configuration $(ONEKVM_BUILD_CONF))
endif
# $(call build-conf-apply,<variable>,<setting>)
define build-conf-apply
ifneq ($$(and $$(filter $(2)=%,$$(BUILD_CONF_VALUES)),$$(call build-conf-may-set,$(1))),)
$(1) := $$(patsubst $(2)=%,%,$$(filter $(2)=%,$$(BUILD_CONF_VALUES)))
endif
endef
$(eval $(call build-conf-apply,ONEKVM_EDITION,edition))
$(eval $(call build-conf-apply,ONEKVM_RELEASE_CHANNEL,release_channel))
$(eval $(call build-conf-apply,ONEKVM_COMPONENT_LOCAL_MIRROR,component_local_mirror))
# Always define these, even empty, so scripts/kas.sh does not reread the file.
ONEKVM_EDITION ?= standard
ONEKVM_RELEASE_CHANNEL ?= preview
ONEKVM_COMPONENT_LOCAL_MIRROR ?=
# Official prebuilt Rust, Go and Node.js (prebuilt) or OE's compiled toolchains
# (source); each language follows ONEKVM_TOOLCHAIN unless set itself.
ONEKVM_TOOLCHAIN ?= prebuilt
ONEKVM_RUST_TOOLCHAIN ?= $(ONEKVM_TOOLCHAIN)
ONEKVM_GO_TOOLCHAIN ?= $(ONEKVM_TOOLCHAIN)
ONEKVM_NODE_TOOLCHAIN ?= $(ONEKVM_TOOLCHAIN)

KAS ?= $(REPO_DIR)/scripts/kas.sh

OE_X86_BOOT_RUNS ?= 20
OE_X86_SMOKE_BOOT_RUNS ?= 3
OE_X86_AB_CYCLES ?= 20

export ONEKVM_MACHINE ONEKVM_EDITION ONEKVM_RELEASE_CHANNEL ONEKVM_RELEASE_ID ONEKVM_COMPONENT_LOCAL_MIRROR ONEKVM_BUILD_CONF
export ONEKVM_TOOLCHAIN ONEKVM_RUST_TOOLCHAIN ONEKVM_GO_TOOLCHAIN ONEKVM_NODE_TOOLCHAIN

# One invocation represents one command. Its prerequisites share OE/QEMU state.
.NOTPARALLEL:

.PHONY: _selected-machine
_selected-machine:
	@if [ -z "$(SELECTED_KAS)" ] || [ -z "$(SELECTED_BUILD_DIR)" ]; then \
		printf 'Unsupported ONEKVM_MACHINE=%s; run make config machine\n' '$(ONEKVM_MACHINE)' >&2; \
		exit 2; \
	fi

define require-kas
	if [ -z "$(1)" ]; then printf '%s is not available for ONEKVM_MACHINE=%s\n' '$(2)' '$(ONEKVM_MACHINE)' >&2; exit 2; fi
endef
