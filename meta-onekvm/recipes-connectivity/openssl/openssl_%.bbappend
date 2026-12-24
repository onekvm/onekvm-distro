# Provide the socket BIO implementation on Linux targets. Applications must
# still opt in on each SSL context, and unsupported kernels use userspace TLS.
EXTRA_OECONF:append:class-target = " enable-ktls"
