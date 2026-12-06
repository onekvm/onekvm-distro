SHELL := /bin/sh
.DEFAULT_GOAL := help

# Resolve this before includes, so paths stay relative to the repository root.
REPO_DIR := $(abspath $(dir $(lastword $(MAKEFILE_LIST))))

include $(REPO_DIR)/mk/common.mk
include $(REPO_DIR)/mk/machines.mk
include $(REPO_DIR)/mk/config.mk
include $(REPO_DIR)/mk/build.mk
include $(REPO_DIR)/mk/dev.mk
include $(REPO_DIR)/mk/feed.mk
include $(REPO_DIR)/mk/check.mk
include $(REPO_DIR)/mk/test.mk
include $(REPO_DIR)/mk/workspace.mk
include $(REPO_DIR)/mk/help.mk
include $(REPO_DIR)/mk/dispatch.mk
