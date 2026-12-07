# OneKVM release verification: SHA-256 digests and P-256 signatures.
# Keep key formats native to opkg/OpenPGP and RAUC/CMS.
GPG_PATH = "/work/signing/gnupg-p256"
PACKAGE_FEED_GPG_NAME = "OneKVM Development Feed <dev-feed@onekvm.local>"
PACKAGE_FEED_GPG_PASSPHRASE_FILE = "/work/signing/passphrase"
PACKAGE_FEED_GPG_SIGNATURE_TYPE = "ASC"
ONEKVM_RAUC_KEY_FILE ??= "/work/signing/rauc/development-p256.key.pem"
ONEKVM_RAUC_CERT_FILE ??= "/work/signing/rauc/development-p256.cert.pem"
