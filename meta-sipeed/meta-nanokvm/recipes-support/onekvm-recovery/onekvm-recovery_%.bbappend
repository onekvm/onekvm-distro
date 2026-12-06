# The OLED shows Recovery and the installation before /boot is mounted.
ONEKVM_RECOVERY_MODULES:onekvm-nanokvm = "onekvm-oled.ko onekvm-installing-oled.ko"
ONEKVM_RECOVERY_WEB_DEPENDS:append:onekvm-nanokvm = " onekvm-nanokvm-oled:do_deploy onekvm-nanokvm-firstboot:do_deploy"
