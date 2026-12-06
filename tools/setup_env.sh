#!/usr/bin/env bash
set -euo pipefail

# Initialize or check the host build environment for onekvm-distro.
# Usage: bash tools/setup_env.sh [options]

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
REPO_DIR=$(CDPATH= cd -- "$SCRIPT_DIR/.." && pwd)

CHECK_ONLY=0
AUTO_YES=0
DO_PULL=1
DO_MACHINE=1
ENGINE="${ONEKVM_CONTAINER_ENGINE:-}"
MACHINE=""
CONF_FILE=""

usage() {
    cat <<'EOF'
Usage: bash tools/setup_env.sh [options]

Initialize or check the Linux host environment for building onekvm-distro.

Options:
  --check                 Check prerequisites only; do not install packages, pull images, or modify files
  -y, --yes               Install missing host packages without prompting (uses sudo if not root)
  --engine <docker|podman>
                          Select container engine explicitly (default: auto-detect like scripts/kas.sh)
  --machine <name>        Save default machine into .env via `make config machine`
  --conf <file>           Use an alternate build configuration file when showing final config
  --no-pull               Skip pre-pulling the pinned kas container image
  --no-machine            Skip selecting or saving a default machine
  -h, --help              Show this help message
EOF
}

while [ $# -gt 0 ]; do
    case "$1" in
        --check)
            CHECK_ONLY=1
            shift
            ;;
        -y|--yes)
            AUTO_YES=1
            shift
            ;;
        --engine)
            [ $# -ge 2 ] || { echo "error: --engine requires an argument" >&2; exit 2; }
            ENGINE=$2
            shift 2
            ;;
        --engine=*)
            ENGINE=${1#*=}
            shift
            ;;
        --machine)
            [ $# -ge 2 ] || { echo "error: --machine requires an argument" >&2; exit 2; }
            MACHINE=$2
            shift 2
            ;;
        --machine=*)
            MACHINE=${1#*=}
            shift
            ;;
        --conf)
            [ $# -ge 2 ] || { echo "error: --conf requires an argument" >&2; exit 2; }
            CONF_FILE=$2
            shift 2
            ;;
        --conf=*)
            CONF_FILE=${1#*=}
            shift
            ;;
        --no-pull)
            DO_PULL=0
            shift
            ;;
        --no-machine)
            DO_MACHINE=0
            shift
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            echo "error: unknown option: $1" >&2
            usage >&2
            exit 2
            ;;
    esac
done

if [ -n "$ENGINE" ] && [ "$ENGINE" != "docker" ] && [ "$ENGINE" != "podman" ]; then
    echo "error: --engine must be docker or podman (got: $ENGINE)" >&2
    exit 2
fi

if [ -n "$MACHINE" ]; then
    case "$MACHINE" in
        *[!A-Za-z0-9._-]*)
            echo "error: invalid machine name: $MACHINE" >&2
            exit 2
            ;;
    esac
fi

info()  { printf '[info] %s\n' "$*"; }
ok()    { printf '[ok]   %s\n' "$*"; }
warn()  { printf '[warn] %s\n' "$*" >&2; }
err()   { printf '[err]  %s\n' "$*" >&2; }

# 1. Verify Linux host
HOST_OS=$(uname -s)
if [ "$HOST_OS" != "Linux" ]; then
    err "onekvm-distro requires a Linux host (detected: $HOST_OS)."
    exit 1
fi
ok "Host OS: Linux ($(uname -m))"

# Read pinned KAS_IMAGE from scripts/kas.sh so there is a single source of truth.
KAS_IMAGE_DEFAULT=$(sed -n 's/^KAS_IMAGE=\${KAS_IMAGE:-\([^}]*\)}.*/\1/p' "$REPO_DIR/scripts/kas.sh" | head -n 1)
KAS_IMAGE=${KAS_IMAGE:-${KAS_IMAGE_DEFAULT:-ghcr.io/siemens/kas/kas:5.2}}

detect_pkg_mgr() {
    if command -v apt-get >/dev/null 2>&1; then
        echo "apt"
    elif command -v dnf >/dev/null 2>&1; then
        echo "dnf"
    elif command -v pacman >/dev/null 2>&1; then
        echo "pacman"
    elif command -v zypper >/dev/null 2>&1; then
        echo "zypper"
    else
        echo "unknown"
    fi
}

map_pkg_name() {
    local mgr=$1 tool=$2
    case "$mgr:$tool" in
        apt:git|dnf:git|pacman:git|zypper:git) echo "git" ;;
        apt:make|dnf:make|pacman:make|zypper:make) echo "make" ;;
        apt:python3|dnf:python3|zypper:python3) echo "python3" ;;
        pacman:python3) echo "python" ;;
        apt:gpg) echo "gnupg" ;;
        dnf:gpg|pacman:gpg) echo "gnupg" ;;
        zypper:gpg) echo "gpg2" ;;
        apt:openssl|dnf:openssl|pacman:openssl|zypper:openssl) echo "openssl" ;;
        apt:flock|dnf:flock|pacman:flock|zypper:flock) echo "util-linux" ;;
        apt:docker) echo "docker.io" ;;
        dnf:docker) echo "moby-engine" ;;
        pacman:docker|zypper:docker) echo "docker" ;;
        apt:podman|dnf:podman|pacman:podman|zypper:podman) echo "podman" ;;
        *) echo "$tool" ;;
    esac
}

install_cmd_for() {
    local mgr=$1
    shift
    local pkgs=("$@")
    case "$mgr" in
        apt)    printf 'apt-get update && apt-get install -y --no-install-recommends %s' "${pkgs[*]}" ;;
        dnf)    printf 'dnf install -y %s' "${pkgs[*]}" ;;
        pacman) printf 'pacman -Sy --noconfirm --needed %s' "${pkgs[*]}" ;;
        zypper) printf 'zypper --non-interactive install --no-recommends %s' "${pkgs[*]}" ;;
        *)      return 1 ;;
    esac
}

run_privileged() {
    if [ "$(id -u)" -eq 0 ]; then
        "$@"
    elif command -v sudo >/dev/null 2>&1; then
        sudo "$@"
    else
        err "root privileges or sudo are required to install system packages."
        return 1
    fi
}

install_packages() {
    local mgr=$1
    shift
    local pkgs=("$@")
    case "$mgr" in
        apt)
            run_privileged apt-get update
            run_privileged apt-get install -y --no-install-recommends "${pkgs[@]}"
            ;;
        dnf)
            run_privileged dnf install -y "${pkgs[@]}"
            ;;
        pacman)
            run_privileged pacman -Sy --noconfirm --needed "${pkgs[@]}"
            ;;
        zypper)
            run_privileged zypper --non-interactive install --no-recommends "${pkgs[@]}"
            ;;
        *)
            err "Unsupported package manager; install missing packages manually: ${pkgs[*]}"
            return 1
            ;;
    esac
}

confirm_install() {
    local prompt=$1
    if [ "$AUTO_YES" -eq 1 ]; then
        return 0
    fi
    if [ -t 0 ] && [ -t 1 ]; then
        printf '%s [y/N] ' "$prompt"
        read -r reply
        case "$reply" in
            y|Y|yes|YES) return 0 ;;
            *) return 1 ;;
        esac
    fi
    return 1
}

# 2. Check required base tools
REQUIRED_TOOLS=(git make python3 gpg openssl flock)
MISSING_TOOLS=()
for tool in "${REQUIRED_TOOLS[@]}"; do
    if command -v "$tool" >/dev/null 2>&1; then
        ok "Found $tool ($(command -v "$tool"))"
    else
        MISSING_TOOLS+=("$tool")
        warn "Missing required tool: $tool"
    fi
done

# 3. Check container engine (docker or podman)
NEED_ENGINE_PKG=""
if [ -n "$ENGINE" ]; then
    if ! command -v "$ENGINE" >/dev/null 2>&1; then
        NEED_ENGINE_PKG="$ENGINE"
        warn "Missing selected container engine: $ENGINE"
    fi
else
    if ! command -v docker >/dev/null 2>&1 && ! command -v podman >/dev/null 2>&1; then
        NEED_ENGINE_PKG="docker"
        warn "Missing container engine: neither docker nor podman was found"
    fi
fi

# Install missing packages if not in --check mode
if [ "${#MISSING_TOOLS[@]}" -gt 0 ] || [ -n "$NEED_ENGINE_PKG" ]; then
    PKG_MGR=$(detect_pkg_mgr)
    PKGS=()
    for tool in "${MISSING_TOOLS[@]}"; do
        pkg=$(map_pkg_name "$PKG_MGR" "$tool")
        PKGS+=("$pkg")
    done
    if [ -n "$NEED_ENGINE_PKG" ]; then
        PKGS+=("$(map_pkg_name "$PKG_MGR" "$NEED_ENGINE_PKG")")
    fi
    # Deduplicate while preserving order
    DEDUP_PKGS=()
    for p in "${PKGS[@]}"; do
        skip=0
        for existing in "${DEDUP_PKGS[@]:-}"; do
            if [ "$existing" = "$p" ]; then
                skip=1
                break
            fi
        done
        [ "$skip" -eq 0 ] && DEDUP_PKGS+=("$p")
    done

    if [ "$CHECK_ONLY" -eq 1 ]; then
        err "Missing required packages: ${DEDUP_PKGS[*]}"
        if cmd=$(install_cmd_for "$PKG_MGR" "${DEDUP_PKGS[@]}"); then
            info "Install with: sudo $cmd"
        fi
        exit 1
    fi

    if [ "$PKG_MGR" = "unknown" ]; then
        err "Cannot auto-install missing tools (${MISSING_TOOLS[*]} ${NEED_ENGINE_PKG}): unsupported package manager."
        exit 1
    fi

    cmd=$(install_cmd_for "$PKG_MGR" "${DEDUP_PKGS[@]}")
    info "Required packages to install: ${DEDUP_PKGS[*]}"
    if confirm_install "Run 'sudo $cmd'?"; then
        install_packages "$PKG_MGR" "${DEDUP_PKGS[@]}"
    else
        err "Installation declined or non-interactive shell without --yes."
        info "Run manually: sudo $cmd"
        info "Or re-run: bash tools/setup_env.sh --yes"
        exit 1
    fi

    # Re-verify required tools after installation
    for tool in "${REQUIRED_TOOLS[@]}"; do
        if ! command -v "$tool" >/dev/null 2>&1; then
            err "Tool still missing after install: $tool"
            exit 1
        fi
    done
fi

# 4. Resolve and verify working container engine (matching scripts/kas.sh priority)
ACTIVE_ENGINE="$ENGINE"
if [ -z "$ACTIVE_ENGINE" ]; then
    if command -v docker >/dev/null 2>&1 && docker info >/dev/null 2>&1; then
        ACTIVE_ENGINE="docker"
    elif command -v podman >/dev/null 2>&1; then
        ACTIVE_ENGINE="podman"
    elif command -v docker >/dev/null 2>&1; then
        ACTIVE_ENGINE="docker"
    else
        err "No container engine (docker or podman) is available."
        exit 1
    fi
fi

if "$ACTIVE_ENGINE" info >/dev/null 2>&1; then
    ok "Container engine ready: $ACTIVE_ENGINE"
else
    err "Container engine '$ACTIVE_ENGINE' is installed but not usable by the current user."
    if [ "$ACTIVE_ENGINE" = "docker" ]; then
        info "Ensure the Docker daemon is running: sudo systemctl enable --now docker"
        info "Grant current user access: sudo usermod -aG docker \"\$USER\" && newgrp docker"
        info "Or use rootless Podman instead: ONEKVM_CONTAINER_ENGINE=podman"
    else
        info "Verify rootless Podman works: podman info"
    fi
    exit 1
fi

# 5. Optional host checks (informational only)
if command -v rsync >/dev/null 2>&1; then
    ok "Optional tool found: rsync"
else
    info "Optional tool not installed: rsync (only needed for 'make feed publish')"
fi

if [ -r /dev/kvm ] && [ -w /dev/kvm ]; then
    ok "Optional device ready: /dev/kvm (for x86 QEMU/KVM acceptance tests)"
else
    info "Optional device unavailable: /dev/kvm (only needed for 'make test x86')"
fi

AVAIL_KIB=$(df -Pk "$REPO_DIR" | awk 'NR==2 {print $4}')
if [ -n "$AVAIL_KIB" ]; then
    AVAIL_GIB=$((AVAIL_KIB / 1024 / 1024))
    if [ "$AVAIL_GIB" -lt 50 ]; then
        warn "Available disk space on $REPO_DIR is ${AVAIL_GIB} GiB (50+ GiB recommended for full OE builds)."
    else
        ok "Disk space on $REPO_DIR: ${AVAIL_GIB} GiB available"
    fi
fi

# 6. Pre-pull pinned kas container image
if [ "$CHECK_ONLY" -eq 1 ]; then
    if "$ACTIVE_ENGINE" image inspect "$KAS_IMAGE" >/dev/null 2>&1; then
        ok "kas image cached locally: $KAS_IMAGE"
    else
        info "kas image not pulled yet: $KAS_IMAGE (will be pulled on first build or setup)"
    fi
elif [ "$DO_PULL" -eq 1 ]; then
    if "$ACTIVE_ENGINE" image inspect "$KAS_IMAGE" >/dev/null 2>&1; then
        ok "kas image already present: $KAS_IMAGE"
    else
        info "Pulling pinned kas container image: $KAS_IMAGE"
        "$ACTIVE_ENGINE" pull "$KAS_IMAGE"
        ok "Pulled $KAS_IMAGE"
    fi
else
    info "Skipping kas image pull (--no-pull)"
fi

# 7. Select default machine if requested or unconfigured
if [ "$CHECK_ONLY" -eq 0 ] && [ "$DO_MACHINE" -eq 1 ]; then
    HAS_CONF_MACHINE=""
    CHECK_CONF="${CONF_FILE:-$REPO_DIR/build.conf}"
    if [ -f "$CHECK_CONF" ]; then
        HAS_CONF_MACHINE=$("$REPO_DIR/scripts/build-config.sh" machine "$CHECK_CONF" 2>/dev/null || true)
    fi
    HAS_ENV_MACHINE=""
    if [ -f "$REPO_DIR/.env" ]; then
        HAS_ENV_MACHINE=$(sed -n 's/^ONEKVM_MACHINE=//p' "$REPO_DIR/.env" | tail -n 1)
    fi

    if [ -n "$MACHINE" ]; then
        info "Saving default machine: $MACHINE"
        make -C "$REPO_DIR" config machine MACHINE="$MACHINE"
    elif [ -n "$HAS_CONF_MACHINE" ]; then
        ok "Default machine already set in $CHECK_CONF: $HAS_CONF_MACHINE"
    elif [ -n "$HAS_ENV_MACHINE" ]; then
        ok "Default machine already set in .env: $HAS_ENV_MACHINE"
    elif [ -t 0 ] && [ -t 1 ]; then
        info "Select a default machine:"
        make -C "$REPO_DIR" config machine
    else
        info "No default machine configured yet; set one with: make config machine MACHINE=onekvm-nanokvm"
    fi
fi

echo
ok "Build environment is ready."
if [ -n "$CONF_FILE" ]; then
    info "Inspect config: make CONF=$CONF_FILE config show"
    info "Build image:    make CONF=$CONF_FILE build image"
else
    info "Inspect config: make config show"
    info "Build image:    make build image"
fi
