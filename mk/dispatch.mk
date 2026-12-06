# GNU Make sees each word as a goal. Resolve one command before any recipe runs,
# then make every supplied word depend on the same dispatch target.
space := $(subst ,, )
slash-path = $(subst $(space),/,$(strip $(1)))

REQUEST_GOALS := $(strip $(MAKECMDGOALS))
COMMAND_WORDS := $(or $(REQUEST_GOALS),help)

ifeq ($(firstword $(COMMAND_WORDS)),help)
COMMAND_HELP := 1
COMMAND_WORDS := $(wordlist 2,$(words $(COMMAND_WORDS)),$(COMMAND_WORDS))
else ifeq ($(lastword $(COMMAND_WORDS)),help)
COMMAND_HELP := 1
# Drop only the final word; "help" in a recipe argument remains an error.
COMMAND_WORDS := $(wordlist 1,$(shell expr $(words $(COMMAND_WORDS)) - 1),$(COMMAND_WORDS))
endif
COMMAND_PATH := $(call slash-path,$(COMMAND_WORDS))

# Package and extension commands accept a list of operands, not more commands.
ifeq ($(COMMAND_HELP),)
ifneq ($(filter build/package build/extension,$(call slash-path,$(wordlist 1,2,$(COMMAND_WORDS)))),)
COMMAND_PATH := $(call slash-path,$(wordlist 1,2,$(COMMAND_WORDS)))
COMMAND_ARGS := $(wordlist 3,$(words $(COMMAND_WORDS)),$(COMMAND_WORDS))
ifeq ($(COMMAND_ARGS),)
COMMAND_HELP := 1
endif
endif
endif

HELP_TOPIC := $(or $(COMMAND_PATH),root)
ifeq ($(COMMAND_HELP),1)
# A leaf's help shows its surrounding command group.
ifeq ($(filter $(HELP_TOPIC),$(HELP_TOPICS)),)
ifneq ($(COMMAND_TARGET_$(COMMAND_PATH)),)
HELP_TOPIC := $(or $(filter-out .,$(patsubst %/,%,$(dir $(COMMAND_PATH)))),root)
endif
endif
ifeq ($(filter $(HELP_TOPIC),$(HELP_TOPICS)),)
$(error unknown help topic '$(COMMAND_WORDS)'; use make help)
endif
DISPATCH_TARGET := _help
else ifneq ($(COMMAND_TARGET_$(COMMAND_PATH)),)
DISPATCH_TARGET := $(COMMAND_TARGET_$(COMMAND_PATH))
else ifneq ($(filter $(COMMAND_PATH),$(HELP_TOPICS)),)
DISPATCH_TARGET := _help
else
$(error unknown command '$(COMMAND_WORDS)'; use make help$(if $(HELP_CHILDREN_$(firstword $(COMMAND_WORDS))), $(firstword $(COMMAND_WORDS))))
endif

IMAGE_KIND := $(if $(filter build/image/%,$(COMMAND_PATH)),$(filter-out default,$(lastword $(COMMAND_WORDS))))
FEED_ACTION := $(if $(filter feed/%,$(COMMAND_PATH)),$(lastword $(COMMAND_WORDS)),stage)

# Reject command words before Make can turn them into BitBake arguments.
MAKE_VERBS := help setup $(HELP_CHILDREN_root) $(foreach topic,$(HELP_TOPICS),$(HELP_CHILDREN_$(topic)))
resolve-extension = $(or $(EXTENSION_RECIPES_$(1)),$(EXTENSION_RECIPES_$(patsubst onekvm-extension-%,%,$(1))),$(if $(filter onekvm-%,$(1)),$(1)))

ifeq ($(DISPATCH_TARGET),_build-package)
PACKAGE_SPEC := $(COMMAND_ARGS)
$(foreach name,$(PACKAGE_SPEC),$(if $(filter $(name),$(MAKE_VERBS)),$(error package name '$(name)' collides with a command)))
$(foreach name,$(filter $(PACKAGE_ALIASES),$(PACKAGE_SPEC)),$(if $(PACKAGE_ALIAS_$(name)_$(ONEKVM_MACHINE)),,$(error package '$(name)' is not available for ONEKVM_MACHINE=$(ONEKVM_MACHINE))))
PACKAGE_TARGETS := $(strip $(foreach name,$(PACKAGE_SPEC),$(or $(PACKAGE_ALIAS_$(name)_$(ONEKVM_MACHINE)),$(name))))
endif
ifeq ($(DISPATCH_TARGET),_build-extension)
EXTENSION_SPEC := $(COMMAND_ARGS)
$(foreach name,$(EXTENSION_SPEC),$(if $(filter $(name),$(MAKE_VERBS)),$(error extension name '$(name)' collides with a command)))
$(foreach name,$(EXTENSION_SPEC),$(if $(call resolve-extension,$(name)),,$(error unknown extension '$(name)'; known: $(EXTENSION_KEYS) host)))
EXTENSION_TARGETS := $(strip $(foreach name,$(EXTENSION_SPEC),$(call resolve-extension,$(name))))
endif

.PHONY: _dispatch $(sort $(or $(REQUEST_GOALS),help))
_dispatch: $(DISPATCH_TARGET)
$(sort $(or $(REQUEST_GOALS),help)): _dispatch
	@:
