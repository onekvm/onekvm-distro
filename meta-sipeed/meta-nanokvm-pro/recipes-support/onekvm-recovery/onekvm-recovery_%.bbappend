# The Recovery screen uses the panel driver from the kernel deploy.
ONEKVM_RECOVERY_MODULES:onekvm-nanokvm-pro = "pro-recovery-fbtft.ko:fbtft.ko pro-recovery-fb_jd9853.ko:fb_jd9853.ko"
ONEKVM_RECOVERY_WEB_DEPENDS:append:onekvm-nanokvm-pro = " virtual/kernel:do_deploy"
