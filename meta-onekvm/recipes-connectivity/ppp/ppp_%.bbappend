# pppd 2.5 built with OpenSSL loads the OpenSSL legacy provider for MD4 and
# exits at startup when it is missing. OpenSSL is built without that provider,
# so pppd uses its own MD4/MD5/SHA1/DES code. MPPE encryption runs in the
# kernel. Only the unused EAP-TLS and PEAP support is lost.
PACKAGECONFIG:remove = "openssl"
EXTRA_OECONF += "--disable-eaptls --disable-peap"
