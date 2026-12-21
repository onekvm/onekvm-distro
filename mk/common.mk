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
$(eval $(call build-conf-apply,ONEKVM_JOBS,jobs))
$(eval $(call build-conf-apply,ONEKVM_BB_NUMBER_THREADS,bb_number_threads))
$(eval $(call build-conf-apply,ONEKVM_PARALLEL_MAKE_JOBS,parallel_make_jobs))
$(eval $(call build-conf-apply,ONEKVM_ZSTD_THREADS,zstd_threads))
$(eval $(call build-conf-apply,ONEKVM_BB_PRESSURE_MAX_MEMORY,bb_pressure_max_memory))
$(eval $(call build-conf-apply,ONEKVM_RUST_CACHE,rust_cache))
$(eval $(call build-conf-apply,ONEKVM_RUST_CACHE_SIZE,rust_cache_size))
$(eval $(call build-conf-apply,ONEKVM_SSTATE_MIRRORS,sstate_mirrors))
$(eval $(call build-conf-apply,ONEKVM_BB_HASHSERVE_UPSTREAM,bb_hashserve_upstream))
# Always define these, even empty, so scripts/kas.sh does not reread the file.
ONEKVM_ROOT_VERITY ?= $(if $(filter onekvm-qemux86-64,$(ONEKVM_MACHINE)),1,0)
export ONEKVM_ROOT_VERITY
ONEKVM_EDITION ?= standard
ONEKVM_RELEASE_CHANNEL ?= preview
ONEKVM_COMPONENT_LOCAL_MIRROR ?=
# Official prebuilt Rust, Go and Node.js (prebuilt) or OE's compiled toolchains
# (source); each language follows ONEKVM_TOOLCHAIN unless set itself.
ONEKVM_TOOLCHAIN ?= prebuilt
ONEKVM_RUST_TOOLCHAIN ?= $(ONEKVM_TOOLCHAIN)
ONEKVM_GO_TOOLCHAIN ?= $(ONEKVM_TOOLCHAIN)
ONEKVM_NODE_TOOLCHAIN ?= $(ONEKVM_TOOLCHAIN)
# Build parallelism and cache defaults (override via .env, build.conf, env or CLI).
HOST_CPUS := $(shell n=$$(nproc 2>/dev/null || getconf _NPROCESSORS_ONLN 2>/dev/null || echo 8); awk 'BEGIN { n = ARGV[1]; print n ~ /^[1-9][0-9]*$$/ ? n : 8 }' "$$n")
DEFAULT_ZSTD_THREADS := $(shell awk 'BEGIN { n = ARGV[1] + 0; if (n > 8) print 8; else print n }' "$(HOST_CPUS)")
ONEKVM_JOBS ?= $(HOST_CPUS)
ONEKVM_BB_NUMBER_THREADS ?= $(ONEKVM_JOBS)
ONEKVM_PARALLEL_MAKE_JOBS ?= $(ONEKVM_JOBS)
ONEKVM_ZSTD_THREADS ?= $(DEFAULT_ZSTD_THREADS)
ONEKVM_BB_PRESSURE_MAX_MEMORY ?= 20000
ONEKVM_RUST_CACHE ?= 1
ONEKVM_RUST_CACHE_SIZE ?= 200G
ONEKVM_SSTATE_MIRRORS ?=
ONEKVM_BB_HASHSERVE_UPSTREAM ?=

KAS ?= $(REPO_DIR)/scripts/kas.sh

OE_X86_BOOT_RUNS ?= 20
OE_X86_SMOKE_BOOT_RUNS ?= 3
OE_X86_AB_CYCLES ?= 20

export ONEKVM_MACHINE ONEKVM_EDITION ONEKVM_RELEASE_CHANNEL ONEKVM_RELEASE_ID ONEKVM_PREVIEW_TIMESTAMP ONEKVM_COMPONENT_LOCAL_MIRROR ONEKVM_BUILD_CONF
export ONEKVM_RAUC_SIGNING ONEKVM_RAUC_RELEASE_DIR
export ONEKVM_TOOLCHAIN ONEKVM_RUST_TOOLCHAIN ONEKVM_GO_TOOLCHAIN ONEKVM_NODE_TOOLCHAIN
export ONEKVM_JOBS ONEKVM_BB_NUMBER_THREADS ONEKVM_PARALLEL_MAKE_JOBS ONEKVM_ZSTD_THREADS
export ONEKVM_BB_PRESSURE_MAX_MEMORY ONEKVM_RUST_CACHE ONEKVM_RUST_CACHE_SIZE
export ONEKVM_SSTATE_MIRRORS ONEKVM_BB_HASHSERVE_UPSTREAM
export ONEKVM_CONTAINER_ENGINE ONEKVM_CONTAINER_PIDS_LIMIT KAS_WORK_DIR KAS_IMAGE
export ONEKVM_PARSE_CACHE_DAYS ONEKVM_BUILDSTATS_DAYS ONEKVM_SSTATE_DAYS
export ONEKVM_SEED_GIT_MIRRORS ONEKVM_DISABLE_PRIVATE_LAYER ONEKVM_RELEASE_WORKTREES
export http_proxy https_proxy no_proxy all_proxy HTTP_PROXY HTTPS_PROXY NO_PROXY ALL_PROXY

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
