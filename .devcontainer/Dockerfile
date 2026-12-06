FROM mcr.microsoft.com/devcontainers/base:bookworm

# OE/toolchains stay in the kas container launched by scripts/kas.sh.
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        make \
        gnupg \
        openssl \
        python3 \
        rsync \
        util-linux \
        qemu-system-arm \
    && rm -rf /var/lib/apt/lists/*
