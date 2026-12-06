# Command paths map to the existing OpenEmbedded actions.
COMMAND_TARGET_feed/build := _feed-build
COMMAND_TARGET_feed/stage := _feed
COMMAND_TARGET_feed/publish := _feed-publish
COMMAND_TARGET_feed/serve := _feed

.PHONY: _feed-build _feed-publish _feed

_feed-build: _selected-machine
	ONEKVM_COMPONENT_TARGETS=packagegroup-onekvm-feed-tools KAS_BUILD_DIR=$(SELECTED_BUILD_DIR) $(KAS) shell $(SELECTED_KAS) \
		-c 'bitbake packagegroup-onekvm-feed-tools'

_feed-publish: _feed-build _feed

_feed: _selected-machine
	@ONEKVM_MACHINE='$(ONEKVM_MACHINE)' \
		OE_DIR='$(OE_DIR)' \
		ENV_FILE='$(ENV_FILE)' \
		$(if $(FEED_PRODUCT),FEED_PRODUCT='$(FEED_PRODUCT)') \
		$(if $(FEED_VERSION),FEED_VERSION='$(FEED_VERSION)') \
		$(if $(FEED_BASE_URL),FEED_BASE_URL='$(FEED_BASE_URL)') \
		$(if $(FEED_DEST),FEED_DEST='$(FEED_DEST)') \
		$(if $(FEED_ROOT),FEED_ROOT='$(FEED_ROOT)') \
		$(if $(FEED_PORT),FEED_PORT='$(FEED_PORT)') \
		$(SHELL) $(REPO_DIR)/scripts/publish-feed.sh $(or $(FEED_ACTION),stage)
