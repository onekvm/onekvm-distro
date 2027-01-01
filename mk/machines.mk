KAS_X86 := kas/x86_64.yml
KAS_NANOKVM := kas/nanokvm-sd.yml
KAS_NANOKVM_FIRMWARE := kas/nanokvm-firmware.yml
KAS_NANOKVM_NFS := kas/nanokvm-nfs.yml
KAS_NANOKVM_KERNEL_UPDATE := kas/nanokvm-kernel-update.yml
KAS_NANOKVM_BOOTSTRAP := kas/nanokvm-sd-bootstrap-plain.yml
KAS_PICOKVM_KERNEL := kas/picokvm-kernel.yml
KAS_PICOKVM_NFS := kas/picokvm-nfs.yml
KAS_PICOKVM_SD := kas/picokvm-sd.yml
KAS_NANOKVM_PRO_KERNEL := kas/nanokvm-pro-kernel.yml
KAS_NANOKVM_PRO_NFS := kas/nanokvm-pro-nfs.yml
KAS_NANOKVM_GO_KERNEL := kas/nanokvm-go-kernel.yml
KAS_CHECK_LAYER := kas/check-layer.yml

# Generic targets use the machine selected by `make config machine`. Keep every
# machine in an isolated OE build directory when its kernel/toolchain differs.
MACHINE_KAS_onekvm-nanokvm := $(KAS_NANOKVM)
MACHINE_KAS_onekvm-picokvm := kas/picokvm-system.yml
MACHINE_KAS_onekvm-nanokvm-pro := kas/nanokvm-pro-system.yml
MACHINE_KAS_onekvm-nanokvm-go := kas/nanokvm-go-system.yml
MACHINE_KAS_onekvm-qemux86-64 := $(KAS_X86)

MACHINE_BUILD_DIR_onekvm-nanokvm := /work/build
MACHINE_BUILD_DIR_onekvm-picokvm := /work/build-picokvm
MACHINE_BUILD_DIR_onekvm-nanokvm-pro := /work/build-nanokvm-pro
MACHINE_BUILD_DIR_onekvm-nanokvm-go := /work/build-nanokvm-go
MACHINE_BUILD_DIR_onekvm-qemux86-64 := /work/build-qemux86-64

SELECTED_KAS = $(MACHINE_KAS_$(ONEKVM_MACHINE))
SELECTED_BUILD_DIR = $(MACHINE_BUILD_DIR_$(ONEKVM_MACHINE))

# The kernel and every out-of-tree module built against it. A new kernel
# release needs all of them rebuilt together.
KERNEL_MODULES_ax620e := onekvm-ax620e-media-modules onekvm-npu-kernel-module-ax630c \
	onekvm-device-nanokvm-kernel-module-lazy-cma onekvm-kernel-module-nbd
KERNEL_TARGETS_onekvm-nanokvm := virtual/kernel onekvm-video-soph-mmf-modules onekvm-device-nanokvm-wireless-modules onekvm-nanokvm-oled \
	onekvm-device-nanokvm-aic8800-modules \
	onekvm-device-nanokvm-kernel-module-lazy-cma onekvm-device-nanokvm-kernel-module-spacc-offload onekvm-kernel-module-nbd
KERNEL_TARGETS_onekvm-picokvm := virtual/kernel onekvm-device-nanokvm-kernel-module-lazy-cma onekvm-kernel-module-nbd
KERNEL_TARGETS_onekvm-nanokvm-pro := virtual/kernel $(KERNEL_MODULES_ax620e) onekvm-device-nanokvm-pro-wireless-modules
KERNEL_TARGETS_onekvm-nanokvm-go := virtual/kernel $(KERNEL_MODULES_ax620e) onekvm-device-nanokvm-go-wireless-modules
KERNEL_TARGETS_onekvm-qemux86-64 := virtual/kernel onekvm-kernel-module-nbd
KERNEL_TARGETS = $(or $(KERNEL_TARGETS_$(ONEKVM_MACHINE)),virtual/kernel)

PACKAGE_ALIAS_mmf_onekvm-nanokvm := onekvm-video-soph-mmf-runtime onekvm-video-soph-mmf
PACKAGE_ALIAS_rk-mpp_onekvm-picokvm := onekvm-video-rk-mpp
PACKAGE_ALIASES := mmf rk-mpp

comma := ,
COMPONENT_LOCK := $(REPO_DIR)/kas/components.lock
MACHINE_COMPONENT_LOCK := $(REPO_DIR)/kas/components-machines.lock
EXTENSION_COMPONENT_LOCK := $(REPO_DIR)/kas/components-extensions.lock
PRIVATE_COMPONENT_LOCK := $(WORKSPACE)/meta-onekvm-private/conf/components.lock
LOCAL_COMPONENT_LOCK := $(or $(ONEKVM_LOCAL_COMPONENT_LOCK),$(REPO_DIR)/kas/components-local.lock)
component-extensions = $(shell if [ -r '$(1)' ]; then awk -F '|' '/^[[:space:]]*(#|$$)/{next} NF>=6 {printf "%s@%s ", $$1, $$6}' '$(1)'; fi)
COMPONENT_EXTENSIONS := $(call component-extensions,$(COMPONENT_LOCK)) \
	$(call component-extensions,$(MACHINE_COMPONENT_LOCK)) \
	$(call component-extensions,$(EXTENSION_COMPONENT_LOCK)) \
	$(call component-extensions,$(PRIVATE_COMPONENT_LOCK)) \
	$(call component-extensions,$(LOCAL_COMPONENT_LOCK))
$(foreach rec,$(COMPONENT_EXTENSIONS),$(eval EXTENSION_RECIPES_$(firstword $(subst @, ,$(rec))) := $(subst $(comma), ,$(lastword $(subst @, ,$(rec))))))
EXTENSION_KEYS := $(foreach rec,$(COMPONENT_EXTENSIONS),$(firstword $(subst @, ,$(rec))))
EXTENSION_RECIPES_host := $(EXTENSION_RECIPES_extension-host)

FIRMWARE_KAS_onekvm-nanokvm := $(KAS_NANOKVM_FIRMWARE)
FIRMWARE_KAS_onekvm-nanokvm-go := kas/nanokvm-go-firmware.yml
FIRMWARE_KAS_onekvm-picokvm := kas/picokvm-firmware.yml
FIRMWARE_KAS_onekvm-nanokvm-pro := kas/nanokvm-pro-firmware.yml
FIRMWARE_KAS = $(FIRMWARE_KAS_$(ONEKVM_MACHINE))

QEMU_onekvm-picokvm := $(REPO_DIR)/scripts/picokvm-qemu.sh --smoke
QEMU_CMD = $(QEMU_$(ONEKVM_MACHINE))

IMAGE_KAS_onekvm-nanokvm := $(KAS_NANOKVM)
IMAGE_KAS_onekvm-qemux86-64 := $(KAS_X86)
IMAGE_KAS_onekvm-picokvm := $(KAS_PICOKVM_SD)
IMAGE_KAS_onekvm-nanokvm-pro := kas/nanokvm-pro-sd.yml
IMAGE_KAS_sd_onekvm-nanokvm := $(KAS_NANOKVM)
IMAGE_KAS_nfs_onekvm-nanokvm := $(KAS_NANOKVM_NFS)
IMAGE_KAS_nfs_onekvm-picokvm := $(KAS_PICOKVM_NFS)
IMAGE_KAS_nfs_onekvm-nanokvm-pro := $(KAS_NANOKVM_PRO_NFS)
IMAGE_KAS_sd_onekvm-picokvm := $(KAS_PICOKVM_SD)
IMAGE_KAS_sd_onekvm-nanokvm-pro := kas/nanokvm-pro-sd.yml
IMAGE_KAS_emmc_onekvm-nanokvm-pro := kas/nanokvm-pro-emmc.yml
IMAGE_KAS_bootstrap-plain_onekvm-nanokvm := $(KAS_NANOKVM_BOOTSTRAP)
IMAGE_KAS_kernel-update_onekvm-nanokvm := $(KAS_NANOKVM_KERNEL_UPDATE)
IMAGE_KAS = $(if $(IMAGE_KIND),$(IMAGE_KAS_$(IMAGE_KIND)_$(ONEKVM_MACHINE)),$(IMAGE_KAS_$(ONEKVM_MACHINE)))

IMAGE_KAS_onekvm-nanokvm-go := kas/nanokvm-go-sd.yml
IMAGE_KAS_sd_onekvm-nanokvm-go := kas/nanokvm-go-sd.yml
IMAGE_KAS_nfs_onekvm-nanokvm-go := kas/nanokvm-go-nfs.yml
