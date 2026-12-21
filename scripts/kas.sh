#!/bin/sh

set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
REPO_DIR=$(CDPATH= cd -- "$SCRIPT_DIR/.." && pwd)
WORKSPACE_DIR=$("$SCRIPT_DIR/build-config.sh" workspace)
# Make resolves build.conf and exports every setting, even empty ones. A direct
# kas.sh call fills only the settings its environment leaves unset.
ONEKVM_BUILD_CONF=${ONEKVM_BUILD_CONF-$REPO_DIR/build.conf}
if [ -z "${ONEKVM_MACHINE:-}" ]; then
    ONEKVM_MACHINE=$("$SCRIPT_DIR/build-config.sh" machine "$ONEKVM_BUILD_CONF")
fi
ONEKVM_MACHINE=${ONEKVM_MACHINE:-onekvm-nanokvm}
case "$ONEKVM_MACHINE" in
    *[!A-Za-z0-9._-]*|'')
        echo "ONEKVM_MACHINE contains invalid characters: $ONEKVM_MACHINE" >&2
        exit 2
        ;;
esac
build_conf_values=$("$SCRIPT_DIR/build-config.sh" values "$ONEKVM_BUILD_CONF" "$ONEKVM_MACHINE")
for build_conf_value in $build_conf_values; do
    case "$build_conf_value" in
        edition=*) [ -n "${ONEKVM_EDITION+set}" ] || ONEKVM_EDITION=${build_conf_value#*=} ;;
        release_channel=*) [ -n "${ONEKVM_RELEASE_CHANNEL+set}" ] || ONEKVM_RELEASE_CHANNEL=${build_conf_value#*=} ;;
        component_local_mirror=*) [ -n "${ONEKVM_COMPONENT_LOCAL_MIRROR+set}" ] || ONEKVM_COMPONENT_LOCAL_MIRROR=${build_conf_value#*=} ;;
        jobs=*) [ -n "${ONEKVM_JOBS+set}" ] || ONEKVM_JOBS=${build_conf_value#*=} ;;
        bb_number_threads=*) [ -n "${ONEKVM_BB_NUMBER_THREADS+set}" ] || ONEKVM_BB_NUMBER_THREADS=${build_conf_value#*=} ;;
        parallel_make_jobs=*) [ -n "${ONEKVM_PARALLEL_MAKE_JOBS+set}" ] || ONEKVM_PARALLEL_MAKE_JOBS=${build_conf_value#*=} ;;
        zstd_threads=*) [ -n "${ONEKVM_ZSTD_THREADS+set}" ] || ONEKVM_ZSTD_THREADS=${build_conf_value#*=} ;;
        bb_pressure_max_memory=*) [ -n "${ONEKVM_BB_PRESSURE_MAX_MEMORY+set}" ] || ONEKVM_BB_PRESSURE_MAX_MEMORY=${build_conf_value#*=} ;;
        rust_cache=*) [ -n "${ONEKVM_RUST_CACHE+set}" ] || ONEKVM_RUST_CACHE=${build_conf_value#*=} ;;
        rust_cache_size=*) [ -n "${ONEKVM_RUST_CACHE_SIZE+set}" ] || ONEKVM_RUST_CACHE_SIZE=${build_conf_value#*=} ;;
        sstate_mirrors=*) [ -n "${ONEKVM_SSTATE_MIRRORS+set}" ] || ONEKVM_SSTATE_MIRRORS=${build_conf_value#*=} ;;
        bb_hashserve_upstream=*) [ -n "${ONEKVM_BB_HASHSERVE_UPSTREAM+set}" ] || ONEKVM_BB_HASHSERVE_UPSTREAM=${build_conf_value#*=} ;;
    esac
done

# Each machine gets its own generated kas and signing state. The traditional
# KAS work directory remains shared: its build subdirectories, downloads and
# sstate are already separated or concurrency-safe.
KAS_STATE_REL=${ONEKVM_KAS_STATE_REL:-.oe/$ONEKVM_MACHINE}
case "$KAS_STATE_REL" in
    .oe/*) ;;
    *) echo "ONEKVM_KAS_STATE_REL must be inside .oe/" >&2; exit 2 ;;
esac
case "/$KAS_STATE_REL/" in
    *[!A-Za-z0-9._/-]*|*/../*|*/./*)
        echo "invalid ONEKVM_KAS_STATE_REL: $KAS_STATE_REL" >&2; exit 2 ;;
esac
KAS_STATE_DIR=$REPO_DIR/$KAS_STATE_REL
# A linked worktree shares the main checkout's downloads, sstate and build
# dirs. Its own .oe stays a real directory: kas rejects fragments whose git
# root differs from the kas file, and a symlink into the main tree does that.
WORKTREE_MAIN_REPO=
if [ -f "$REPO_DIR/.git" ]; then
    common_gitdir=$(git -C "$REPO_DIR" rev-parse --git-common-dir)
    main_repo=$(dirname -- "$common_gitdir")
    if [ "$main_repo" != "$REPO_DIR" ] && [ -d "$main_repo/.oe" ]; then
        WORKTREE_MAIN_REPO=$main_repo
        if [ -L "$REPO_DIR/.oe" ]; then
            echo "$REPO_DIR/.oe is a symlink. Use a real directory so kas state stays in this worktree." >&2
            exit 2
        fi
        KAS_WORK_DIR=${KAS_WORK_DIR:-$main_repo/.oe}
        mkdir -p "$REPO_DIR/.oe"
        if [ ! -e "$REPO_DIR/.oe/locks" ] && [ -d "$main_repo/.oe/locks" ]; then
            # -n: when a concurrent start made the link first, replace it
            # instead of following it and linking inside the main locks.
            ln -sfn "$main_repo/.oe/locks" "$REPO_DIR/.oe/locks"
        fi
    fi
fi
KAS_WORK_DIR=${KAS_WORK_DIR:-$REPO_DIR/.oe}
KAS_BUILD_DIR=${KAS_BUILD_DIR:-/work/build}
KAS_IMAGE=${KAS_IMAGE:-ghcr.io/siemens/kas/kas:5.2}
ONEKVM_EDITION=${ONEKVM_EDITION:-standard}
ONEKVM_RELEASE_CHANNEL=${ONEKVM_RELEASE_CHANNEL:-preview}
ONEKVM_RAUC_SIGNING=${ONEKVM_RAUC_SIGNING:-development}
ONEKVM_RAUC_RELEASE_DIR=${ONEKVM_RAUC_RELEASE_DIR:-$KAS_WORK_DIR/signing/release-rauc}
ONEKVM_DEBUG_WORKTREES=${ONEKVM_DEBUG_WORKTREES:-}
ONEKVM_RELEASE_WORKTREES=${ONEKVM_RELEASE_WORKTREES:-}
ONEKVM_COMPONENT_LOCAL_MIRROR=${ONEKVM_COMPONENT_LOCAL_MIRROR:-}
ONEKVM_DISABLE_COMPONENTS=${ONEKVM_DISABLE_COMPONENTS:-}
ONEKVM_DISABLE_DEV_REPOS=${ONEKVM_DISABLE_DEV_REPOS:-}
ONEKVM_DEV_REPO_HOST_PATH=${ONEKVM_DEV_REPO_HOST_PATH:-}
ONEKVM_PARSE_CACHE_DAYS=${ONEKVM_PARSE_CACHE_DAYS:-7}
ONEKVM_BUILDSTATS_DAYS=${ONEKVM_BUILDSTATS_DAYS:-7}
ONEKVM_SSTATE_DAYS=${ONEKVM_SSTATE_DAYS:-30}
for days in ONEKVM_PARSE_CACHE_DAYS ONEKVM_BUILDSTATS_DAYS ONEKVM_SSTATE_DAYS; do
    eval "value=\$$days"
    case "$value" in
        ''|*[!0-9]*) echo "$days must be a number of days (0 keeps all)" >&2; exit 2 ;;
    esac
done
ONEKVM_SEED_GIT_MIRRORS=${ONEKVM_SEED_GIT_MIRRORS:-1}
case "$ONEKVM_SEED_GIT_MIRRORS" in
	0|1) ;;
	*) echo "ONEKVM_SEED_GIT_MIRRORS must be 0 or 1" >&2; exit 2 ;;
esac
# Official prebuilt Rust, Go and Node.js releases, or OE's own compiled
# toolchains (source). The per-language variables default to ONEKVM_TOOLCHAIN.
ONEKVM_TOOLCHAIN=${ONEKVM_TOOLCHAIN:-prebuilt}
ONEKVM_RUST_TOOLCHAIN=${ONEKVM_RUST_TOOLCHAIN:-$ONEKVM_TOOLCHAIN}
ONEKVM_GO_TOOLCHAIN=${ONEKVM_GO_TOOLCHAIN:-$ONEKVM_TOOLCHAIN}
ONEKVM_NODE_TOOLCHAIN=${ONEKVM_NODE_TOOLCHAIN:-$ONEKVM_TOOLCHAIN}
for toolchain in ONEKVM_TOOLCHAIN ONEKVM_RUST_TOOLCHAIN ONEKVM_GO_TOOLCHAIN ONEKVM_NODE_TOOLCHAIN; do
	eval "value=\$$toolchain"
	case "$value" in
		prebuilt|source) ;;
		*) echo "$toolchain must be prebuilt or source" >&2; exit 2 ;;
	esac
done
case "${ONEKVM_ROOT_VERITY:-}" in
    ''|0|1) ;;
    *) echo "ONEKVM_ROOT_VERITY must be 0 or 1" >&2; exit 2 ;;
esac
case "$ONEKVM_EDITION" in
	standard|pro) ;;
	*) echo "ONEKVM_EDITION must be standard or pro" >&2; exit 2 ;;
esac
case "$ONEKVM_RELEASE_CHANNEL" in
	preview|stable) ;;
	*) echo "ONEKVM_RELEASE_CHANNEL must be preview or stable" >&2; exit 2 ;;
esac
if [ "$ONEKVM_RELEASE_CHANNEL" = preview ]; then
	# Keep one timestamp for every task in this invocation. It is written to
	# the generated edition fragment so BitBake and all image tasks agree.
	ONEKVM_PREVIEW_TIMESTAMP=${ONEKVM_PREVIEW_TIMESTAMP:-$(date -u +%Y%m%dT%H%M%SZ)}
	if [ "${#ONEKVM_PREVIEW_TIMESTAMP}" -ne 16 ] || \
		! printf '%s\n' "$ONEKVM_PREVIEW_TIMESTAMP" | grep -Eq '^[0-9]{8}T[0-9]{6}Z$'; then
		echo "ONEKVM_PREVIEW_TIMESTAMP must use YYYYMMDDTHHMMSSZ" >&2
		exit 2
	fi
else
	# A preview identifier must never leak into a stable release fragment.
	ONEKVM_PREVIEW_TIMESTAMP=
fi
case "$ONEKVM_RAUC_SIGNING" in
	development|release) ;;
	*) echo "ONEKVM_RAUC_SIGNING must be development or release" >&2; exit 2 ;;
esac

host_cpus=$(nproc 2>/dev/null || getconf _NPROCESSORS_ONLN 2>/dev/null || echo 8)
case "$host_cpus" in
    ''|*[!0-9]*|0) host_cpus=8 ;;
esac
default_zstd_threads=$host_cpus
if [ "$default_zstd_threads" -gt 8 ]; then
    default_zstd_threads=8
fi
ONEKVM_JOBS=${ONEKVM_JOBS:-$host_cpus}
ONEKVM_BB_NUMBER_THREADS=${ONEKVM_BB_NUMBER_THREADS:-$ONEKVM_JOBS}
ONEKVM_PARALLEL_MAKE_JOBS=${ONEKVM_PARALLEL_MAKE_JOBS:-$ONEKVM_JOBS}
ONEKVM_ZSTD_THREADS=${ONEKVM_ZSTD_THREADS:-$default_zstd_threads}
ONEKVM_BB_PRESSURE_MAX_MEMORY=${ONEKVM_BB_PRESSURE_MAX_MEMORY-20000}
ONEKVM_RUST_CACHE=${ONEKVM_RUST_CACHE:-1}
ONEKVM_RUST_CACHE_SIZE=${ONEKVM_RUST_CACHE_SIZE:-200G}
ONEKVM_SSTATE_MIRRORS=${ONEKVM_SSTATE_MIRRORS:-}
ONEKVM_BB_HASHSERVE_UPSTREAM=${ONEKVM_BB_HASHSERVE_UPSTREAM:-}

for count_var in ONEKVM_JOBS ONEKVM_BB_NUMBER_THREADS ONEKVM_PARALLEL_MAKE_JOBS ONEKVM_ZSTD_THREADS; do
    eval "value=\$$count_var"
    case "$value" in
        ''|0*|*[!0-9]*) echo "$count_var must be a positive integer" >&2; exit 2 ;;
    esac
done
case "$ONEKVM_BB_PRESSURE_MAX_MEMORY" in
    ''|0) bb_pressure_max_memory_value= ;;
    0*|*[!0-9]*) echo "ONEKVM_BB_PRESSURE_MAX_MEMORY must be 0 or a positive integer" >&2; exit 2 ;;
    *) bb_pressure_max_memory_value=$ONEKVM_BB_PRESSURE_MAX_MEMORY ;;
esac
case "$ONEKVM_RUST_CACHE" in
    1|yes|true|on) ONEKVM_RUST_CACHE=1 ;;
    0|no|false|off) ONEKVM_RUST_CACHE=0 ;;
    *) echo "ONEKVM_RUST_CACHE must be 0 or 1" >&2; exit 2 ;;
esac
if ! printf '%s\n' "$ONEKVM_RUST_CACHE_SIZE" | grep -Eq '^[1-9][0-9]*([KkMmGgTtPp]i?[Bb]?)?$'; then
    echo "ONEKVM_RUST_CACHE_SIZE must be a size such as 200G or 50GiB" >&2
    exit 2
fi
sstate_mirrors_value=
case "$ONEKVM_SSTATE_MIRRORS" in
    ''|off|none) ;;
    *\"*|*\'*|*\\*|*\$*|*\`*)
        echo "ONEKVM_SSTATE_MIRRORS contains unsupported characters" >&2
        exit 2
        ;;
    'file://.* '*)
        sstate_mirrors_value=$ONEKVM_SSTATE_MIRRORS
        ;;
    *)
        for mirror_url in $(printf '%s' "$ONEKVM_SSTATE_MIRRORS" | tr ',' ' '); do
            mirror_url=${mirror_url%/}
            case "$mirror_url" in
                http://*|https://*|file://*) ;;
                *)
                    echo "ONEKVM_SSTATE_MIRRORS entry must start with http://, https://, or file://: $mirror_url" >&2
                    exit 2
                    ;;
            esac
            sstate_mirrors_value="${sstate_mirrors_value:+$sstate_mirrors_value }file://.* ${mirror_url}/PATH;downloadfilename=PATH"
        done
        ;;
esac
bb_hashserve_upstream_value=
case "$ONEKVM_BB_HASHSERVE_UPSTREAM" in
    ''|off|none) ;;
    *)
        if ! printf '%s\n' "$ONEKVM_BB_HASHSERVE_UPSTREAM" | grep -Eq '^(wss?://)?[A-Za-z0-9._-]+(:[0-9]+)(/[A-Za-z0-9._/-]*)?$|^wss?://[A-Za-z0-9._-]+(/[A-Za-z0-9._/-]*)?$'; then
            echo "ONEKVM_BB_HASHSERVE_UPSTREAM must be host:port or ws(s)://..." >&2
            exit 2
        fi
        bb_hashserve_upstream_value=$ONEKVM_BB_HASHSERVE_UPSTREAM
        ;;
esac

# The workspace repositories this machine reads (scripts/workspace-repos).
# Components come from GitHub at their pinned commits, unless the local
# component mirror is selected, which reads every one from the workspace.
workspace_repos=$("$SCRIPT_DIR/workspace-repos.sh" "$ONEKVM_MACHINE") || exit 2
for entry in $workspace_repos; do
    source_repo=${entry%%|*}
    if [ ! -d "$WORKSPACE_DIR/$source_repo/.git" ]; then
        echo "missing source repository: $WORKSPACE_DIR/$source_repo (run make workspace setup)" >&2
        exit 1
    fi
    for branch in $(printf '%s' "${entry##*|}" | tr ',' ' '); do
        if ! git -C "$WORKSPACE_DIR/$source_repo" rev-parse -q --verify "refs/heads/$branch" >/dev/null; then
            echo "missing branch $branch in $WORKSPACE_DIR/$source_repo (run make workspace setup)" >&2
            exit 1
        fi
    done
done
# meta-onekvm-private builds Core from source and replaces the prebuilt Core
# recipe of meta-onekvm. ONEKVM_DISABLE_PRIVATE_LAYER=1 builds with the
# prebuilt Core even when the layer is present.
ONEKVM_DISABLE_PRIVATE_LAYER=${ONEKVM_DISABLE_PRIVATE_LAYER:-}
PRIVATE_LAYER=
if [ -z "$ONEKVM_DISABLE_PRIVATE_LAYER" ] && [ -f "$WORKSPACE_DIR/meta-onekvm-private/conf/layer.conf" ]; then
    PRIVATE_LAYER=/sources/meta-onekvm-private
    if [ ! -d "$WORKSPACE_DIR/onekvm-core/.git" ]; then
        echo "missing source repository: $WORKSPACE_DIR/onekvm-core (meta-onekvm-private builds Core from it)" >&2
        exit 1
    fi
fi
if [ "$ONEKVM_EDITION" = pro ] && [ -z "$PRIVATE_LAYER" ]; then
    echo "the Pro edition needs meta-onekvm-private in the workspace" >&2
    exit 1
fi

mkdir -p "$KAS_WORK_DIR" "$KAS_STATE_DIR"
LOCK_KEY=$(printf '%s' "$KAS_BUILD_DIR" | sed 's/[^A-Za-z0-9._-]/_/g')
STATE_LOCK_DEFAULT=$REPO_DIR/.oe/locks/onekvm-state-$ONEKVM_MACHINE.lock
if [ "$KAS_STATE_REL" != ".oe/$ONEKVM_MACHINE" ]; then
    STATE_LOCK_DEFAULT=$KAS_STATE_DIR/state.lock
fi
STATE_LOCK=${ONEKVM_STATE_LOCK:-$STATE_LOCK_DEFAULT}
BUILD_LOCK=${ONEKVM_BUILD_LOCK:-$REPO_DIR/.oe/locks/onekvm-build-$LOCK_KEY.lock}
mkdir -p "$(dirname -- "$STATE_LOCK")" "$(dirname -- "$BUILD_LOCK")"
exec 8>"$STATE_LOCK"
printf 'waiting for %s state lock: %s\n' "$ONEKVM_MACHINE" "$STATE_LOCK" >&2
flock -x 8
printf 'acquired %s state lock: %s\n' "$ONEKVM_MACHINE" "$STATE_LOCK" >&2
exec 9>"$BUILD_LOCK"
printf 'waiting for %s build lock: %s\n' "$ONEKVM_MACHINE" "$BUILD_LOCK" >&2
flock -x 9
printf 'acquired %s build lock: %s\n' "$ONEKVM_MACHINE" "$BUILD_LOCK" >&2

if [ "${1:-}" = "--host-command" ]; then
    shift
    [ "$#" -gt 0 ] || {
        echo "--host-command requires a command" >&2
        exit 2
    }
    exec "$@"
fi
if [ "${1:-}" = "--prune-debug-builds" ]; then
    shift
    case "$KAS_BUILD_DIR" in
        /work/*) exec python3 "$SCRIPT_DIR/prune-debug-builds.py" \
            "$KAS_WORK_DIR/${KAS_BUILD_DIR#/work/}" "$KAS_STATE_DIR" "$@" ;;
        *) echo "cannot locate the host build directory for $KAS_BUILD_DIR" >&2; exit 2 ;;
    esac
fi

# Debug sources from build.conf and ONEKVM_DEBUG_WORKTREES, one
# "repository|spec|path" line each. Resolve them under the locks: a configured
# branch may need a new worktree.
DEBUG_SOURCES=$("$SCRIPT_DIR/build-config.sh" debug "$ONEKVM_BUILD_CONF" "$ONEKVM_MACHINE" \
    "$REPO_DIR/.oe/worktrees" "$ONEKVM_DEBUG_WORKTREES")
DEBUG_REQUESTED_REPOS=$(printf '%s\n' "$DEBUG_SOURCES" | cut -d '|' -f 1 | paste -sd ',' -)
DEBUG_SOURCES=$(printf '%s\n' "$DEBUG_SOURCES" | sed \
    -e 's/^onekvm-firmware-lt6911uxc|/onekvm-capture-firmware|/' \
    -e 's/^onekvm-nanokvm-recovery|/onekvm-recovery|/' \
    -e 's/^onekvm-generic-v4l2|/onekvm-video-v4l2|/' \
    -e 's/^onekvm-extension-plugin-market|/onekvm-extension-plugin-marketplace|/')
DEBUG_REPOS=$(printf '%s\n' "$DEBUG_SOURCES" | awk -F '|' 'NF { printf "%s%s", separator, $1; separator = "," }')
is_debug_repo() {
    case ",$DEBUG_REPOS," in
        *",$1,"*) return 0 ;;
    esac
    return 1
}

# Git resolves a repository's alternate object directories
# (objects/info/alternates) before reading objects, and fails on objects
# it cannot reach. Mount each one read-only at its host path, following
# chains. A linked worktree's Git directory is mounted at its host path,
# so its relative entries resolve there; a repository mounted under
# /sources resolves relative entries inside the workspace, and only its
# absolute entries need a mount.
ALTERNATE_GIT_DIRS=' '
ALTERNATE_GIT_MOUNTS=
mount_git_alternates() {
    pending_objects=$1
    relative_alternates=$2
    while [ -n "$pending_objects" ]; do
        objects=${pending_objects%%|*}
        case "$pending_objects" in
            *'|'*) pending_objects=${pending_objects#*|} ;;
            *) pending_objects= ;;
        esac
        if [ -r "$objects/info/alternates" ]; then
            while IFS= read -r alternate; do
                case "$alternate" in
                    ''|'#'*) continue ;;
                    /*) ;;
                    *)
                        [ "$relative_alternates" = yes ] || continue
                        alternate=$objects/$alternate
                        ;;
                esac
                alternate=$(CDPATH= cd -- "$alternate" 2>/dev/null && pwd) || continue
                case "$alternate" in
                    *[[:space:]]*|*'|'*)
                        echo "Git alternate object path must not contain whitespace or |: $alternate" >&2
                        exit 2
                        ;;
                esac
                case "$ALTERNATE_GIT_DIRS" in
                    *" $alternate "*) ;;
                    *)
                        ALTERNATE_GIT_DIRS="$ALTERNATE_GIT_DIRS$alternate "
                        ALTERNATE_GIT_MOUNTS="$ALTERNATE_GIT_MOUNTS -v $alternate:$alternate:ro"
                        pending_objects=${pending_objects:+$pending_objects|}$alternate
                        ;;
                esac
            done <"$objects/info/alternates"
        fi
        relative_alternates=yes
    done
}

# Release worktrees are checked-out extension repositories mounted read-only at
# /sources. Their layer path defaults to oe-recipes and their HEAD supplies
# the recipe source revision without inheriting externalsrc.
RELEASE_SPECS=
RELEASE_REPOS=
RELEASE_GIT_MOUNTS=
RELEASE_GIT_DIRS=' '
RELEASE_RECIPES=' '
is_release_repo() {
    case ",$RELEASE_REPOS," in
        *",$1,"*) return 0 ;;
    esac
    return 1
}
# Split the list without expanding glob characters in invalid entries.
set -f
release_entry=$(printf '%s' "$ONEKVM_RELEASE_WORKTREES" | tr ',' ' ')
for release_spec in $release_entry; do
    release_repo=${release_spec%%:*}
    release_layer=${release_spec#*:}
    if [ "$release_layer" = "$release_spec" ]; then
        release_layer=oe-recipes
    fi
    case "$release_repo" in
        ''|.|..|*[!A-Za-z0-9._-]*)
            echo "invalid ONEKVM_RELEASE_WORKTREES repository: $release_repo" >&2
            exit 2
            ;;
    esac
    case "/$release_layer/" in
        *[!A-Za-z0-9._/-]*|*//*|*/../*|*/./*)
            echo "invalid ONEKVM_RELEASE_WORKTREES layer for $release_repo: $release_layer" >&2
            exit 2
            ;;
    esac
    case ",$DEBUG_REQUESTED_REPOS,$DEBUG_REPOS," in
        *",$release_repo,"*)
            echo "repository $release_repo cannot be listed in both ONEKVM_DEBUG_WORKTREES and ONEKVM_RELEASE_WORKTREES" >&2
            exit 2
            ;;
    esac
    if is_release_repo "$release_repo"; then
        echo "duplicate repository in ONEKVM_RELEASE_WORKTREES: $release_repo" >&2
        exit 2
    fi
    release_source_dir=$WORKSPACE_DIR/$release_repo
    [ -d "$release_source_dir" ] || {
        echo "release worktree does not exist: $release_source_dir" >&2
        exit 1
    }
    [ -d "$release_source_dir/$release_layer" ] || {
        echo "release worktree layer does not exist: $release_source_dir/$release_layer" >&2
        exit 1
    }
    [ -e "$release_source_dir/.git" ] &&
        release_sha=$(git -c safe.directory='*' -C "$release_source_dir" rev-parse --verify HEAD 2>/dev/null) || {
        echo "release worktree has no Git HEAD: $release_source_dir" >&2
        exit 1
    }
    case "$release_sha" in
        *[!0-9a-f]*|'') echo "release worktree HEAD must be lowercase hexadecimal: $release_source_dir" >&2; exit 1 ;;
    esac
    [ "${#release_sha}" -eq 40 ] || {
        echo "release worktree HEAD is not a 40-character commit: $release_source_dir" >&2
        exit 1
    }
    recipe_files=$(find -L "$release_source_dir/$release_layer" -name '*.bb' -type f -printf '%f\n')
    recipe_list=$(printf '%s\n' "$recipe_files" | sed 's/\.bb$//; s/_.*//' | LC_ALL=C sort -u)
    for recipe in $recipe_list; do
        case "$recipe" in
            *[!A-Za-z0-9+.-]*)
                echo "invalid recipe name in release worktree $release_repo: $recipe" >&2
                exit 2
                ;;
        esac
        case "$RELEASE_RECIPES" in
            *" $recipe "*)
                echo "recipe $recipe is provided by multiple release worktrees" >&2
                exit 2
                ;;
        esac
        RELEASE_RECIPES="$RELEASE_RECIPES$recipe "
    done
    recipe_list=$(printf '%s\n' "$recipe_list" | paste -sd ' ' -)
    RELEASE_REPOS=${RELEASE_REPOS:+$RELEASE_REPOS,}$release_repo
    RELEASE_SPECS="$RELEASE_SPECS$release_repo|$release_layer|$release_sha|$recipe_list
"
    if [ -f "$release_source_dir/.git" ]; then
        release_common_dir=$(git -c safe.directory='*' -C "$release_source_dir" rev-parse --path-format=absolute --git-common-dir) || exit 2
        case "$release_common_dir" in
            *[[:space:]]*|*'|'*) echo "Git directory path must not contain whitespace or |: $release_common_dir" >&2; exit 2 ;;
        esac
        case "$RELEASE_GIT_DIRS" in
            *" $release_common_dir "*) ;;
            *)
                RELEASE_GIT_DIRS="$RELEASE_GIT_DIRS$release_common_dir "
                RELEASE_GIT_MOUNTS="$RELEASE_GIT_MOUNTS -v $release_common_dir:$release_common_dir:ro"
                mount_git_alternates "$release_common_dir/objects" yes
                ;;
        esac
    elif [ -d "$release_source_dir/.git" ]; then
        mount_git_alternates "$release_source_dir/.git/objects" no
    fi
done
set +f

COMPONENT_LOCK=$REPO_DIR/kas/components.lock
MACHINE_COMPONENT_LOCK=$REPO_DIR/kas/components-machines.lock
EXTENSION_COMPONENT_LOCK=$REPO_DIR/kas/components-extensions.lock
PRIVATE_COMPONENT_LOCK=$WORKSPACE_DIR/meta-onekvm-private/conf/components.lock
# Extensions kept outside the tracked locks, such as a developer's own
# repositories. The file is ignored by Git and optional.
LOCAL_COMPONENT_LOCK=${ONEKVM_LOCAL_COMPONENT_LOCK:-$REPO_DIR/kas/components-local.lock}
[ -r "$LOCAL_COMPONENT_LOCK" ] || LOCAL_COMPONENT_LOCK=/dev/null
DEBUG_MACHINE_COMPONENT_LOCK=/dev/null
DEBUG_EXTENSION_COMPONENT_LOCK=/dev/null
DEBUG_LOCAL_COMPONENT_LOCK=/dev/null
recall_dependency=
if is_debug_repo onekvm-extension-screen-elements &&
    ! is_debug_repo onekvm-extension-recall && ! is_release_repo onekvm-extension-recall; then
    recall_dependency=onekvm-extension-recall
fi
if [ -z "$ONEKVM_DISABLE_COMPONENTS" ]; then
    # The fixed base layers are shared by the machine configurations. Match
    # the other layers by machine, requested recipes, providers or debug repos.
    component_machine=$ONEKVM_MACHINE
    # These standalone configurations do not include the system userspace.
    case "${2:-}" in
        *-kernel.yml|*/nanokvm-firmware.yml|*/nanokvm-pro-firmware.yml|*/picokvm-firmware.yml) component_machine= ;;
    esac
    if [ -r "$PRIVATE_COMPONENT_LOCK" ]; then
        selected_private_lock=$PRIVATE_COMPONENT_LOCK
    else
        selected_private_lock=/dev/null
    fi
    effective_lock=$KAS_STATE_DIR/components.lock
    awk -F '|' -v OFS='|' -v targets="${ONEKVM_COMPONENT_TARGETS:-}" \
        -v debug="$DEBUG_REPOS" -v release="$RELEASE_REPOS" -v machine="$component_machine" \
        -v recall="$recall_dependency" '
        BEGIN {
            count = split(targets, requested, /[[:space:]]+/)
            for (i = 1; i <= count; ++i)
                if (requested[i] != "")
                    wanted[requested[i]] = 1
            count = split(debug, worktrees, ",")
            for (i = 1; i <= count; ++i)
                debug_repos[worktrees[i]] = 1
            count = split(release, worktrees, ",")
            for (i = 1; i <= count; ++i)
                release_repos[worktrees[i]] = 1
        }
        /^[[:space:]]*(#|$)/ || $2 in release_repos { next }
        FILENAME == ARGV[1] { print; next }
        {
            selected = $2 in debug_repos || $2 == recall
            if (machine != "" && index("," $9 ",", "," machine ","))
                selected = 1
            count = split($6 "," $8, recipes, ",")
            for (i = 1; !selected && i <= count; ++i)
                selected = recipes[i] in wanted
            if (selected) {
                NF = 7
                print
            }
        }
    ' "$COMPONENT_LOCK" "$MACHINE_COMPONENT_LOCK" "$EXTENSION_COMPONENT_LOCK" "$selected_private_lock" \
        "$LOCAL_COMPONENT_LOCK" >"$effective_lock"
    COMPONENT_LOCK=$effective_lock
    local_components=$(awk -F '|' -v mirror="$ONEKVM_COMPONENT_LOCAL_MIRROR" '
        /^[[:space:]]*(#|$)/ { next }
        mirror != "" || $3 == "file:///sources/" $2 { print $2 }
    ' "$COMPONENT_LOCK")
    for source_repo in $local_components; do
        if ! is_debug_repo "$source_repo" && [ ! -d "$WORKSPACE_DIR/$source_repo/.git" ]; then
            echo "missing source repository: $WORKSPACE_DIR/$source_repo (required by the component lock)" >&2
            exit 1
        fi
    done
else
    # Debug overrides still need the recipe mapping when layer loading is off.
    DEBUG_MACHINE_COMPONENT_LOCK=$MACHINE_COMPONENT_LOCK
    DEBUG_EXTENSION_COMPONENT_LOCK=$EXTENSION_COMPONENT_LOCK
    DEBUG_LOCAL_COMPONENT_LOCK=$LOCAL_COMPONENT_LOCK
fi
component_layer_selected() {
    [ -z "$ONEKVM_DISABLE_COMPONENTS" ] &&
        awk -F '|' -v repo="$1" '
            !/^[[:space:]]*(#|$)/ && $2 == repo { found = 1 }
            END { exit !found }
        ' "$COMPONENT_LOCK"
}
if [ -n "$recall_dependency" ] && ! component_layer_selected "$recall_dependency"; then
    recall_checkout=$WORKSPACE_DIR/$recall_dependency
    if [ ! -e "$recall_checkout/.git" ]; then
        printf 'The onekvm-extension-screen-elements debug source needs the %s layer. Register it in %s or check out the repository at %s with a local main branch.\n' \
            "$recall_dependency" "${ONEKVM_LOCAL_COMPONENT_LOCK:-$REPO_DIR/kas/components-local.lock}" \
            "$recall_checkout" >&2
        exit 2
    fi
    # Recall supplies both runtime packages. Its unpinned recipe uses main.
    recall_source=$("$SCRIPT_DIR/build-config.sh" debug "" "$ONEKVM_MACHINE" \
        "$REPO_DIR/.oe/worktrees" "$recall_dependency=main")
    DEBUG_SOURCES="$DEBUG_SOURCES
$recall_source"
    DEBUG_REPOS="$DEBUG_REPOS,$recall_dependency"
fi

{
	if [ -n "${ONEKVM_ROOT_VERITY:-}" ]; then
		printf 'ONEKVM_ROOT_VERITY = "%s"\n' "$ONEKVM_ROOT_VERITY"
	fi
	printf 'ONEKVM_EDITION = "%s"\n' "$ONEKVM_EDITION"
	printf 'ONEKVM_RELEASE_CHANNEL = "%s"\n' "$ONEKVM_RELEASE_CHANNEL"
	if [ "$ONEKVM_RELEASE_CHANNEL" = preview ]; then
		printf 'ONEKVM_PREVIEW_TIMESTAMP = "%s"\n' "$ONEKVM_PREVIEW_TIMESTAMP"
	fi
	printf 'ONEKVM_RUST_TOOLCHAIN = "%s"\n' "$ONEKVM_RUST_TOOLCHAIN"
	printf 'ONEKVM_GO_TOOLCHAIN = "%s"\n' "$ONEKVM_GO_TOOLCHAIN"
	printf 'ONEKVM_NODE_TOOLCHAIN = "%s"\n' "$ONEKVM_NODE_TOOLCHAIN"
	printf 'BB_NUMBER_THREADS = "%s"\n' "$ONEKVM_BB_NUMBER_THREADS"
	printf 'PARALLEL_MAKE = "-j %s"\n' "$ONEKVM_PARALLEL_MAKE_JOBS"
	printf 'ZSTD_THREADS = "%s"\n' "$ONEKVM_ZSTD_THREADS"
	printf 'BB_PRESSURE_MAX_MEMORY = "%s"\n' "$bb_pressure_max_memory_value"
	printf 'ONEKVM_RUST_CACHE = "%s"\n' "$ONEKVM_RUST_CACHE"
	printf 'ONEKVM_RUST_CACHE_SIZE = "%s"\n' "$ONEKVM_RUST_CACHE_SIZE"
	if [ -n "$sstate_mirrors_value" ]; then
		printf 'SSTATE_MIRRORS = "%s"\n' "$sstate_mirrors_value"
	fi
	if [ -n "$bb_hashserve_upstream_value" ]; then
		printf 'BB_HASHSERVE_UPSTREAM = "%s"\n' "$bb_hashserve_upstream_value"
	fi
	if [ "$ONEKVM_RAUC_SIGNING" = "release" ]; then
		printf 'ONEKVM_RAUC_KEY_FILE = "/work/release-rauc/signer.key.pem"\n'
		printf 'ONEKVM_RAUC_CERT_FILE = "/work/release-rauc/signer.cert.pem"\n'
	fi
} >"$KAS_STATE_DIR/onekvm-edition.conf"

RELEASE_RAUC_MOUNT=
if [ "$ONEKVM_RAUC_SIGNING" = "release" ]; then
	if [ ! -s "$ONEKVM_RAUC_RELEASE_DIR/signer.key.pem" ] || [ ! -s "$ONEKVM_RAUC_RELEASE_DIR/signer.cert.pem" ]; then
		echo "missing release RAUC signer under $ONEKVM_RAUC_RELEASE_DIR" >&2
		exit 1
	fi
	RELEASE_RAUC_MOUNT="-v $ONEKVM_RAUC_RELEASE_DIR:/work/release-rauc:ro"
fi

# Web UI dist is produced by the onekvm-ui recipe (npm), not here.
# bitbake only builds it when something depends on onekvm-ui.

SIGNING_DIR="$KAS_STATE_DIR/signing"
# Reuse the main checkout's development keys. Generating a new keyring here
# needs a working gpg-agent, and a second key would not match the feed.
if [ -n "$WORKTREE_MAIN_REPO" ] && [ ! -d "$SIGNING_DIR/gnupg-p256/private-keys-v1.d" ]; then
    main_signing=$WORKTREE_MAIN_REPO/.oe/$ONEKVM_MACHINE/signing
    if [ -d "$main_signing/gnupg-p256/private-keys-v1.d" ]; then
        rm -rf "$SIGNING_DIR"
        mkdir -p "$SIGNING_DIR"
        tar -C "$main_signing" --exclude='S.*' -cf - . | tar -C "$SIGNING_DIR" -xf -
    fi
fi
"$SCRIPT_DIR/prepare-verification-keys.sh" "$SIGNING_DIR" "$KAS_WORK_DIR/signing"

# Persistent development repositories are recorded in the ignored .env file.
# Turn those mappings into an ignored kas fragment for this invocation; the
# checked-in kas configurations remain pinned and reproducible.
EXTRA_KAS_CONFIGS=
DEV_REPO_MOUNTS=
DEV_REPO_CONFIG="$KAS_STATE_DIR/onekvm-dev-repos.yml"
DEV_REPO_MOUNTS_FILE="$KAS_STATE_DIR/onekvm-dev-repos.mounts"
: >"$DEV_REPO_MOUNTS_FILE"

# Values that change with a source tree, such as the PR build number, stay out
# of local.conf: any change there makes BitBake parse every recipe again and
# store another full parse cache. onekvm-debug-revision.bbclass reads them
# from one file per recipe, and a changed file reparses only that recipe. The
# file is rewritten only when its content changes, as BitBake compares mtimes.
#   write_revision <kas fragment> <recipe> <KEY=VALUE lines>
REVISION_DIR="$KAS_STATE_DIR/revisions"
write_revision() {
    revision_file="$REVISION_DIR/$2"
    mkdir -p "$REVISION_DIR"
    if [ ! -f "$revision_file" ] || [ "$(cat "$revision_file")" != "$3" ]; then
        printf '%s\n' "$3" >"$revision_file.tmp.$$"
        mv "$revision_file.tmp.$$" "$revision_file"
    fi
    printf '    ONEKVM_DEBUG_REVISION_FILE:pn-%s = "/repo/%s/revisions/%s"\n' \
        "$2" "$KAS_STATE_REL" "$2" >>"$1"
}

if [ -z "$ONEKVM_DISABLE_COMPONENTS" ]; then
    COMPONENT_CONFIG="$KAS_STATE_DIR/onekvm-components.yml"
    "$SCRIPT_DIR/generate-component-kas.sh" \
        "$COMPONENT_LOCK" "$COMPONENT_CONFIG" \
        "$ONEKVM_COMPONENT_LOCAL_MIRROR" "$DEBUG_REPOS"
    EXTRA_KAS_CONFIGS="$EXTRA_KAS_CONFIGS:/repo/$KAS_STATE_REL/onekvm-components.yml"
fi

RELEASE_CONFIG="$KAS_STATE_DIR/onekvm-release-worktrees.yml"
if [ -n "$RELEASE_SPECS" ]; then
    {
        printf '%s\n' \
            'header:' \
            '  version: 21' \
            '' \
            'bblayers_conf_header:' \
            '  onekvm-release-worktrees: |'
        while IFS='|' read -r release_repo release_layer release_sha recipe_list; do
            [ -n "$release_repo" ] || continue
            printf '    BBLAYERS:append = " /sources/%s/%s"\n' \
                "$release_repo" "$release_layer"
        done <<EOF
$RELEASE_SPECS
EOF
        printf '%s\n' \
            '' \
            'local_conf_header:' \
            '  onekvm-release-worktrees: |'
        while IFS='|' read -r release_repo release_layer release_sha recipe_list; do
            [ -n "$release_repo" ] || continue
            for recipe_pn in $recipe_list; do
                printf '    ONEKVM_COMPONENT_SRCREV:pn-%s = "%s"\n' \
                    "$recipe_pn" "$release_sha"
                printf '    ONEKVM_COMPONENT_GIT_URI:pn-%s = "git:///sources/%s;protocol=file;nobranch=1"\n' \
                    "$recipe_pn" "$release_repo"
            done
        done <<EOF
$RELEASE_SPECS
EOF
    } >"$RELEASE_CONFIG"
    EXTRA_KAS_CONFIGS="$EXTRA_KAS_CONFIGS:/repo/$KAS_STATE_REL/onekvm-release-worktrees.yml"
else
    rm -f "$RELEASE_CONFIG"
fi

PRIVATE_LAYER_CONFIG="$KAS_STATE_DIR/onekvm-private-layer.yml"
if [ -n "$PRIVATE_LAYER" ]; then
    printf '%s\n' \
        'header:' \
        '  version: 21' \
        '' \
        'bblayers_conf_header:' \
        '  onekvm-private-layer: |' \
        "    BBLAYERS:append = \" $PRIVATE_LAYER\"" \
        >"$PRIVATE_LAYER_CONFIG"
    EXTRA_KAS_CONFIGS="$EXTRA_KAS_CONFIGS:/repo/$KAS_STATE_REL/onekvm-private-layer.yml"
else
    rm -f "$PRIVATE_LAYER_CONFIG"
fi

if [ -z "$ONEKVM_DISABLE_DEV_REPOS" ] && [ -r "$REPO_DIR/.env" ]; then
    printf '%s\n' \
        'header:' \
        '  version: 21' \
        '' \
        'local_conf_header:' \
        '  onekvm-dev-repos: |' \
        '    INHERIT += "onekvm-debug-revision externalsrc"' \
        >"$DEV_REPO_CONFIG"

    dev_repo_count=0
    dev_repo_seen=' '
    while IFS= read -r mapping; do
        case "$mapping" in
            ONEKVM_DEV_REPO_[A-Za-z0-9_]*=*) ;;
            *) continue ;;
        esac
        key=${mapping%%=*}
        key=${key#ONEKVM_DEV_REPO_}
        payload=${mapping#*=}
        recipe=${payload%%|*}
        remainder=${payload#*|}
        requested=${remainder%%|*}
        source_dir=${remainder#*|}
        if [ "$recipe" = "$payload" ] || [ "$source_dir" = "$remainder" ]; then
            echo "invalid development repository mapping: $mapping" >&2
            exit 2
        fi
        case "$recipe" in
            *[!A-Za-z0-9+_.-]*|'')
                echo "invalid recipe in development repository mapping: $recipe" >&2
                exit 2
                ;;
        esac
        case "$source_dir" in
            /*) ;;
            *) echo "development repository path must be absolute: $source_dir" >&2; exit 2 ;;
        esac
        case "$RELEASE_RECIPES" in
            *" $recipe "*)
                printf 'development repository %s skipped; release worktree provides it\n' "$recipe" >&2
                continue
                ;;
        esac

        [ -d "$source_dir" ] || {
            echo "mapped development repository does not exist: $source_dir" >&2
            echo "disable it with: make dev repo reset RECIPE=$recipe" >&2
            exit 1
        }
        case "$dev_repo_seen" in
            *" $recipe "*) echo "duplicate development repository mapping for $recipe" >&2; exit 2 ;;
        esac
        dev_repo_seen="$dev_repo_seen$recipe "

        # kas writes local_conf_header in key order, so onekvm-dev-repos
        # would replace an explicit ONEKVM_DEBUG_WORKTREES EXTERNALSRC.
        case ",${DEBUG_REPOS}," in
            *",${recipe},"*|*,"${requested}",*)
                printf 'development repository %s skipped; debug worktree overrides it\n' \
                    "$recipe" >&2
                continue
                ;;
        esac

        container_dir=/dev-sources/$key
        state_dir="$KAS_STATE_DIR/dev-repos"
        state_file="$state_dir/$key.state"
        mkdir -p "$state_dir"
        if git -C "$source_dir" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
            dev_index=$(mktemp "$KAS_STATE_DIR/onekvm-dev-index.XXXXXX")
            rm -f "$dev_index"
            tree_id=$(
                export GIT_INDEX_FILE="$dev_index"
                git -C "$source_dir" read-tree HEAD
                git -C "$source_dir" add -A -- .
                git -C "$source_dir" write-tree
            )
            rm -f "$dev_index"
        else
            echo "mapped development repository is not a Git worktree: $source_dir" >&2
            exit 1
        fi

        old_tree_id=
        old_build_id=
        if [ -r "$state_file" ]; then
            read -r old_tree_id old_build_id <"$state_file" || true
        fi
        if [ "$tree_id" = "$old_tree_id" ] && [ -n "$old_build_id" ]; then
            build_id=$old_build_id
        else
            build_id=$(date -u +%Y%m%d%H%M%S)
            case "$old_build_id" in
                ''|*[!0-9]*) ;;
                *)
                    if [ "$build_id" -le "$old_build_id" ]; then
                        build_id=$((old_build_id + 1))
                    fi
                    ;;
            esac
            state_tmp="$state_file.tmp.$$"
            printf '%s %s\n' "$tree_id" "$build_id" >"$state_tmp"
            mv "$state_tmp" "$state_file"
        fi

        printf '    EXTERNALSRC:pn-%s = "%s"\n' \
            "$recipe" "$container_dir" >>"$DEV_REPO_CONFIG"
        printf '    EXTERNALSRC_BUILD:pn-%s = "${WORKDIR}/onekvm-dev-build/%s"\n' \
            "$recipe" "$recipe" >>"$DEV_REPO_CONFIG"
        printf '    EXTERNALSRC_SYMLINKS:pn-%s = ""\n' \
            "$recipe" >>"$DEV_REPO_CONFIG"
        write_revision "$DEV_REPO_CONFIG" "$recipe" "PR_SUFFIX=.dev$build_id"
        printf '%s|%s\n' "$source_dir" "$container_dir" >>"$DEV_REPO_MOUNTS_FILE"
        printf 'development repository: %s (%s) -> %s (tree %s, build %s)\n' \
            "$recipe" "$requested" "$source_dir" "$tree_id" "$build_id" >&2
        dev_repo_count=$((dev_repo_count + 1))
    done <"$REPO_DIR/.env"

    if [ "$dev_repo_count" -gt 0 ]; then
        EXTRA_KAS_CONFIGS="$EXTRA_KAS_CONFIGS:/repo/$KAS_STATE_REL/onekvm-dev-repos.yml"
    else
        rm -f "$DEV_REPO_CONFIG"
    fi
fi

# A debug build may consume selected working trees directly, including
# uncommitted files. Keep the generated kas fragment and its monotonically
# increasing package revision under .oe so release metadata remains pinned and
# reproducible.
DEBUG_RW_MOUNTS=
if [ -n "$DEBUG_SOURCES" ]; then
    # kas requires concatenated configs to share one Git repository. .oe is
    # ignored, but remains inside the onekvm-distro worktree for that check.
    DEBUG_CONFIG="$KAS_STATE_DIR/onekvm-debug-worktrees.yml"
    DEBUG_STATE_DIR="$KAS_STATE_DIR/debug-worktrees"
    mkdir -p "$REPO_DIR/.oe" "$DEBUG_STATE_DIR"

    # Read per-recipe build IDs before externalsrc expands EXTERNALSRC_BUILD.
    printf '%s\n' \
        'header:' \
        '  version: 21' \
        '' \
        'local_conf_header:' \
        '  z-onekvm-debug-worktrees: |' \
        '    INHERIT += "onekvm-debug-revision externalsrc"' \
        >"$DEBUG_CONFIG"

    DEBUG_SEEN=' '
    DEBUG_GIT_DIRS=' '
    # Paths were checked for whitespace and glob characters.
    for debug_source in $DEBUG_SOURCES; do
        source_repo=${debug_source%%|*}
        source_spec=${debug_source#*|}
        source_dir=${source_spec#*|}
        source_spec=${source_spec%%|*}
        component_recipe_list=$(awk -F '|' -v requested="$source_repo" '
            /^[[:space:]]*(#|$)/ { next }
            $2 == requested {
                if (found++)
                    exit 2
                print $6
            }
        ' "$COMPONENT_LOCK" "$DEBUG_MACHINE_COMPONENT_LOCK" "$DEBUG_EXTENSION_COMPONENT_LOCK" \
            "$DEBUG_LOCAL_COMPONENT_LOCK") || {
            echo "duplicate component repository in $COMPONENT_LOCK: $source_repo" >&2
            exit 2
        }
        kernel_revision=
        if [ "$source_repo" = linux-6.18-ax620e ]; then
            # The release carries the worktree HEAD (and whether it is dirty).
            # Only the kernel recipe reads it while parsing; module recipes
            # take the release from the built kernel. So it goes to the
            # kernel's revision file, and a new commit does not change
            # local.conf.
            kernel_rev=$(git -c safe.directory='*' -C "$source_dir" rev-parse HEAD) || exit 2
            kernel_rev=$(printf '%s' "$kernel_rev" | cut -c1-7)
            if [ -n "$(git -c safe.directory='*' -C "$source_dir" status --porcelain --untracked-files=no)" ]; then
                kernel_rev=$kernel_rev-dirty
            fi
            kernel_revision="AX620E_KERNEL_REV=$kernel_rev
"
        fi
        if [ -n "$component_recipe_list" ]; then
            recipe_list=$(printf '%s' "$component_recipe_list" | tr ',' ' ')
        else
            case "$source_repo" in
                onekvm-core)
                    recipe_list=onekvm-core
                    ;;
                onekvm-ui)
                    recipe_list=onekvm-ui
                    ;;
                onekvm-virtual-target|onekvm-qemu-sim)
                    recipe_list="onekvm-qemu-sim onekvm-sim-session"
                    ;;
                onekvm-system-lifecycle)
                    recipe_list="onekvm-watchdog onekvm-persistence onekvm-adb-debug onekvm-rauc-health onekvm-storage-layout onekvm-capture-chip-init onekvm-boot-splash-data"
                    ;;
                onekvm-nanokvm-machine)
                    recipe_list="onekvm-machine-nanokvm onekvm-nanokvm-firstboot"
                    ;;
                onekvm-nanokvm-pro-machine)
                    recipe_list="onekvm-machine-nanokvm-pro onekvm-nanokvm-pro-boot-splash"
                    ;;
                onekvm-nanokvm-go-machine)
                    recipe_list="onekvm-machine-nanokvm-go onekvm-nanokvm-go-boot onekvm-nanokvm-go-init"
                    ;;
                onekvm-picokvm-machine)
                    recipe_list="onekvm-machine-picokvm onekvm-picokvm-init onekvm-picokvm-sd"
                    ;;
                onekvm-recovery)
                    recipe_list=onekvm-recovery
                    ;;
                onekvm-video-v4l2)
                    recipe_list=onekvm-generic-v4l2
                    ;;
                onekvm-video-ax630c)
                    recipe_list=onekvm-video-ax630c
                    ;;
                onekvm-video-rk-mpp)
                    recipe_list=onekvm-video-rk-mpp
                    ;;
                onekvm-screen-display)
                    recipe_list="onekvm-device-screen-display onekvm-screen-ui-native"
                    ;;
                onekvm-extension-screen-display)
                    recipe_list=onekvm-extension-screen-display
                    ;;
                osdrv-sg200x)
                    recipe_list=onekvm-video-soph-mmf-modules
                    ;;
                osdrv-ax620e)
                    recipe_list="onekvm-npu-kernel-module-ax630c onekvm-ax620e-media-modules"
                    ;;
                linux-6.18-sg200x)
                    recipe_list=linux-sophgo
                    ;;
                linux-6.18-ax620e)
                    recipe_list=linux-ax620e
                    ;;
                linux-6.18-rv1106)
                    recipe_list=linux-rv1106
                    ;;
                ax620e_sdk)
                    recipe_list="ax620e-spl onekvm-go-spl onekvm-go-atf"
                    ;;
                onekvm-u-boot)
                    case "$ONEKVM_MACHINE" in
                        onekvm-picokvm) recipe_list=onekvm-picokvm-uboot ;;
                        onekvm-nanokvm-pro) recipe_list=ax620e-uboot ;;
                        *) recipe_list=onekvm-go-uboot ;;
                    esac
                    ;;
                onekvm-lazy-cma)
                    recipe_list=onekvm-device-nanokvm-kernel-module-lazy-cma
                    ;;
                onekvm-npu)
                    recipe_list="onekvm-npu onekvm-extension-npu-runtime"
                    ;;
                linux-sg2002-cryptodma)
                    recipe_list=onekvm-device-nanokvm-kernel-module-spacc-offload
                    ;;
                onekvm-extension-cloud)
                    recipe_list=onekvm-extension-cloud
                    ;;
                onekvm-extension-hid-macro)
                    recipe_list=onekvm-extension-hid-macro
                    ;;
                onekvm-extension-terminal)
                    recipe_list=onekvm-extension-terminal
                    ;;
                onekvm-extension-ocr)
                    recipe_list=onekvm-extension-ocr
                    ;;
                onekvm-extension-hdmi-loopout)
                    recipe_list=onekvm-extension-nanokvm-pro-hdmi-loopout
                    ;;
                onekvm-extension-carplay)
                    recipe_list=onekvm-extension-carplay
                    ;;
                onekvm-extension-example)
                    recipe_list="onekvm-extension-example-runtime-image onekvm-extension-example-toolbox"
                    ;;
                onekvm-extension-recall)
                    recipe_list=onekvm-extension-recall
                    ;;
                onekvm-extension-screen-elements)
                    recipe_list=onekvm-extension-screen-elements
                    ;;
                onekvm-extension-mqtt)
                    recipe_list=onekvm-extension-mqtt
                    ;;
                onekvm-extension-screen-diff)
                    recipe_list=onekvm-extension-screen-diff
                    ;;
                screenFetch)
                    recipe_list=screenfetch
                    ;;
                *)
                    echo "unsupported ONEKVM_DEBUG_WORKTREES entry: $source_repo" >&2
                    echo "supported entries: repositories in kas/components*.lock, onekvm-core, onekvm-ui, onekvm-virtual-target, onekvm-recovery, onekvm-video-v4l2, onekvm-system-lifecycle, onekvm-nanokvm-machine, onekvm-nanokvm-pro-machine, onekvm-nanokvm-go-machine, onekvm-picokvm-machine, onekvm-video-ax630c, onekvm-video-rk-mpp, onekvm-screen-display, onekvm-extension-screen-display, osdrv-sg200x, linux-6.18-sg200x, linux-6.18-ax620e, linux-6.18-rv1106, ax620e_sdk, onekvm-u-boot, linux-sg2002-cryptodma, onekvm-lazy-cma, onekvm-npu, osdrv-ax620e, onekvm-extension-cloud, onekvm-extension-hid-macro, onekvm-extension-terminal, onekvm-extension-hdmi-loopout, onekvm-extension-carplay, onekvm-extension-example, onekvm-extension-recall, onekvm-extension-screen-elements, onekvm-extension-screen-diff, onekvm-extension-mqtt, screenFetch" >&2
                    exit 2
                    ;;
            esac
        fi
        if [ "$source_repo" = onekvm-extension-terminal ]; then
            # Terminal and the fixed-user Codex launcher share the PTY source.
            # Also expose the new recipe while the published component pin
            # still predates the Codex payload.
            case " $recipe_list " in
                *" onekvm-extension-codex "*) ;;
                *) recipe_list="$recipe_list onekvm-extension-codex" ;;
            esac
        fi
        case "$DEBUG_SEEN" in
            *" $source_repo "*) continue ;;
        esac
        DEBUG_SEEN="$DEBUG_SEEN$source_repo "

        [ -d "$source_dir" ] || {
            echo "debug worktree does not exist: $source_dir" >&2
            exit 1
        }
        source_head=
        if [ -e "$source_dir/.git" ]; then
            source_head=$(git -C "$source_dir" rev-parse -q --verify HEAD || true)
        fi
        source_path=$(CDPATH= cd -P -- "$source_dir" && pwd -P)
        source_parent_id=$(stat -Lc '%d:%i' -- "$source_path/..")
        source_identity=$(printf '%s' "$source_path" | sha256sum | cut -c1-24)
        tree_id=$(
            debug_index=$(mktemp "$KAS_STATE_DIR/onekvm-debug-index.XXXXXX")
            trap 'rm -f "$debug_index"' EXIT HUP INT TERM
            rm -f "$debug_index"
            export GIT_INDEX_FILE="$debug_index"
            if [ -e "$source_dir/.git" ]; then
                # A new repository may have no commit yet.
                if [ -n "$source_head" ]; then
                    git -C "$source_dir" read-tree "$source_head"
                fi
                git -C "$source_dir" add -A -- .
                git -C "$source_dir" write-tree
            else
                debug_git=$(mktemp -d "$KAS_STATE_DIR/onekvm-debug-git.XXXXXX")
                trap 'rm -rf "$debug_git"; rm -f "$debug_index"' EXIT HUP INT TERM
                git init -q "$debug_git"
                git -C "$debug_git" --work-tree="$source_dir" add -A -- .
                git -C "$debug_git" write-tree
            fi
        )

        primary_recipe=${recipe_list%% *}
        state_file="$DEBUG_STATE_DIR/$primary_recipe.state"
        old_tree_id=
        old_build_id=
        old_source_identity=
        legacy_build_id=
        if [ -r "$state_file" ]; then
            read -r old_tree_id old_build_id old_source_identity legacy_build_id <"$state_file" || true
        fi
        if [ "$tree_id" = "$old_tree_id" ] && [ -n "$old_build_id" ] &&
            [ "$source_identity" = "$old_source_identity" ] && [ -z "$legacy_build_id" ]; then
            build_id=$old_build_id
        else
            build_id=$(date -u +%Y%m%d%H%M%S)
            case "$old_build_id" in
                ''|*[!0-9]*) ;;
                *)
                    if [ "$build_id" -le "$old_build_id" ]; then
                        build_id=$((old_build_id + 1))
                    fi
                    ;;
            esac
            state_tmp="$state_file.tmp.$$"
            printf '%s %s %s\n' "$tree_id" "$build_id" "$source_identity" >"$state_tmp"
            mv "$state_tmp" "$state_file"
        fi

        for recipe in $recipe_list; do
            case "$recipe" in
                *[!A-Za-z0-9+_.-]*|'')
                    echo "invalid recipe for debug worktree $source_repo: $recipe" >&2
                    exit 2
                    ;;
            esac
            revision=$kernel_revision
            case "$recipe" in
                onekvm-extension-easytier|onekvm-extension-rathole|onekvm-extension-vnt|onekvm-extension-netbird|onekvm-extension-zerotier|onekvm-extension-cloud-jetkvm)
                    # Keep fetching upstream runtimes and Go modules when
                    # the OneKVM extension is built from this worktree.
                    printf '    ONEKVM_EXTENSION_SOURCE:pn-%s = "/sources/%s"\n' \
                        "$recipe" "$source_repo" >>"$DEBUG_CONFIG"
                    revision="${revision}EXTENSION_SOURCE_REV=$tree_id
"
                    ;;
                *)
                    printf '    EXTERNALSRC:pn-%s = "/sources/%s"\n' \
                        "$recipe" "$source_repo" >>"$DEBUG_CONFIG"
                    printf '    EXTERNALSRC_BUILD:pn-%s = "${WORKDIR}/onekvm-debug-build/%s/${ONEKVM_DEBUG_BUILD_ID}"\n' \
                        "$recipe" "$recipe" >>"$DEBUG_CONFIG"
                    printf '    EXTERNALSRC_SYMLINKS:pn-%s = ""\n' \
                        "$recipe" >>"$DEBUG_CONFIG"
                    revision="${revision}DEBUG_BUILD_ID=$source_identity
DEBUG_SOURCE_PATH=$source_path
DEBUG_SOURCE_PARENT_ID=$source_parent_id
"
                    if [ ! -e "$source_dir/.git" ]; then
                        revision="${revision}DEBUG_NON_GIT_TREE=$tree_id
"
                    fi
                    ;;
            esac
            if [ "$source_repo" = onekvm-extension-hid-macro ]; then
                printf '    ONEKVM_COMPONENT_SRCREV:pn-%s = "0000000000000000000000000000000000000000"\n' \
                    "$recipe" >>"$DEBUG_CONFIG"
            fi
            if [ "$source_repo" = onekvm-extension-terminal ]; then
                printf '    ONEKVM_COMPONENT_SRCREV:pn-%s = "0000000000000000000000000000000000000000"\n' \
                    "$recipe" >>"$DEBUG_CONFIG"
            fi
            case "$source_repo" in
                onekvm-extension-cloud|onekvm-extension-example|onekvm-extension-screen-diff|onekvm-extension-mqtt)
                    # Unpublished local components have no release pin yet. The
                    # debug source is already selected through EXTERNALSRC.
                    printf '    ONEKVM_COMPONENT_SRCREV:pn-%s = "0000000000000000000000000000000000000000"\n' \
                        "$recipe" >>"$DEBUG_CONFIG"
                    ;;
            esac
            if [ "$source_repo" = linux-6.18-sg200x ]; then
                printf '%s\n' \
                    '    SOPHGO_KERNEL_SOURCE:pn-linux-sophgo = "${S}"' \
                    >>"$DEBUG_CONFIG"
            else
                revision="${revision}PR_SUFFIX=.debug$build_id"
            fi
            revision=${revision%
}
            [ -z "$revision" ] || write_revision "$DEBUG_CONFIG" "$recipe" "$revision"
        done
        DEBUG_RW_MOUNTS="$DEBUG_RW_MOUNTS -v $source_dir:/sources/$source_repo:rw"
        if [ -f "$source_dir/.git" ]; then
            # A linked worktree points at its repository's Git directory by
            # absolute path; kas clones and externalsrc read it there.
            common_dir=$(git -C "$source_dir" rev-parse --path-format=absolute --git-common-dir)
            case "$common_dir" in
                *[[:space:]]*) echo "Git directory path must not contain spaces: $common_dir" >&2; exit 2 ;;
            esac
            case "$DEBUG_GIT_DIRS" in
                *" $common_dir "*) ;;
                *)
                    DEBUG_GIT_DIRS="$DEBUG_GIT_DIRS$common_dir "
                    DEBUG_RW_MOUNTS="$DEBUG_RW_MOUNTS -v $common_dir:$common_dir:rw"
                    mount_git_alternates "$common_dir/objects" yes
                    ;;
            esac
        elif [ -d "$source_dir/.git" ]; then
            mount_git_alternates "$source_dir/.git/objects" no
        fi
        if [ "$source_spec" = current ]; then
            printf 'debug worktree: %s -> %s (tree %s, build %s)\n' \
                "$source_repo" "$recipe_list" "$tree_id" "$build_id" >&2
        else
            printf 'debug worktree: %s (%s: %s) -> %s (tree %s, build %s)\n' \
                "$source_repo" "$source_spec" "$source_dir" "$recipe_list" "$tree_id" "$build_id" >&2
        fi
    done
    # Add local debug layers that the component lock did not already select.
    unlocked_layers=
    for unlocked in onekvm-extension-carplay onekvm-extension-example onekvm-extension-recall onekvm-extension-screen-elements onekvm-extension-screen-diff onekvm-extension-mqtt; do
        case "$DEBUG_SEEN" in
            *" $unlocked "*)
                if ! component_layer_selected "$unlocked"; then
                    unlocked_layers="$unlocked_layers $unlocked"
                fi
                ;;
        esac
    done
    if [ -n "$unlocked_layers" ]; then
        printf '\nbblayers_conf_header:\n' >>"$DEBUG_CONFIG"
        for unlocked in $unlocked_layers; do
            printf '  z-onekvm-debug-%s: |\n    BBLAYERS:append = " /sources/%s/oe-recipes"\n' \
                "${unlocked#onekvm-extension-}" "$unlocked" >>"$DEBUG_CONFIG"
        done
    fi

    # Component debug worktrees already get their layer from
    # generate-component-kas.sh. Appending the same oe-recipes path here makes
    # BitBake reject the duplicated BBFILE_COLLECTIONS entry.
    EXTRA_KAS_CONFIGS="$EXTRA_KAS_CONFIGS:/repo/$KAS_STATE_REL/onekvm-debug-worktrees.yml"
fi

if [ -n "$EXTRA_KAS_CONFIGS" ]; then
    case "${1:-}" in
        build|checkout|clean|cleansstate|cleanall|purge|diff|dump|for-all-repos|lock|menu|shell)
            kas_command=$1
            shift
            ;;
        *)
            echo "development worktrees require an explicit kas subcommand" >&2
            exit 2
            ;;
    esac
    [ "$#" -gt 0 ] || {
        echo "$kas_command requires a kas configuration" >&2
        exit 2
    }
    kas_config=$1
    shift
    set -- "$kas_command" "$kas_config$EXTRA_KAS_CONFIGS" "$@"
fi

KVM_DEVICE=
if [ -e /dev/kvm ]; then
    KVM_DEVICE=--device=/dev/kvm
fi

DOCKER_TTY=
if [ -t 0 ] && [ -t 1 ]; then
    DOCKER_TTY=-it
fi

# Workspace is mounted read-only at /sources. Kernel trees that OE compiles
# via externalsrc need a writable .git (oe-devtool-tree-sha1). Overlay those
# directories as read-write without opening the rest of the workspace.
KERNEL_RW_MOUNTS=
for kernel_tree in linux-6.18.y linux-6.18-sg200x linux-6.18-rv1106 linux-6.18-ax620e; do
    if ! is_debug_repo "$kernel_tree" && ! is_release_repo "$kernel_tree" && [ -d "$WORKSPACE_DIR/$kernel_tree/.git" ]; then
        KERNEL_RW_MOUNTS="$KERNEL_RW_MOUNTS -v $WORKSPACE_DIR/$kernel_tree:/sources/$kernel_tree:rw"
    fi
done

# externalsrc records its source hash in Git metadata; keep source files read-only.
SOURCE_GIT_RW_MOUNTS=
source_tree=onekvm-extension-screen-display
if ! is_debug_repo "$source_tree" && ! is_release_repo "$source_tree" && [ -d "$WORKSPACE_DIR/$source_tree/.git" ]; then
    SOURCE_GIT_RW_MOUNTS="-v $WORKSPACE_DIR/$source_tree/.git:/sources/$source_tree/.git:rw"
fi

# Every kas run sets the remote URL, fetches, checks out and patches each
# layer repository in the shared KAS_WORK_DIR. Machines hold different
# locks, so two starting together failed on the same .git/config. Prepare the
# repositories with `kas checkout` under one lock for the work directory, then
# build or open the shell without those steps. Other kas commands hold the lock
# for their whole run.
REPOS_LOCK=${ONEKVM_REPOS_LOCK:-$KAS_WORK_DIR/locks/onekvm-kas-repos.lock}
KAS_CHECKOUT_CONFIG=
case "${1:-}:${2:-}" in
    build:|shell:|build:-*|shell:-*) ;;
    build:*|shell:*)
        KAS_CHECKOUT_CONFIG=$2
        kas_command=$1
        shift
        set -- "$kas_command" --skip finish_setup_repos --skip repos_checkout \
            --skip repos_apply_patches "$@"
        ;;
esac

set -- "$KAS_IMAGE" "$@"
if [ -n "$ONEKVM_DEV_REPO_HOST_PATH" ]; then
    case "$ONEKVM_DEV_REPO_HOST_PATH" in
        /*) ;;
        *) echo "ONEKVM_DEV_REPO_HOST_PATH must be absolute" >&2; exit 2 ;;
    esac
    set -- -v "$ONEKVM_DEV_REPO_HOST_PATH:/dev-repo:rw" "$@"
fi
if [ -s "$DEV_REPO_MOUNTS_FILE" ]; then
    while IFS='|' read -r source_dir container_dir; do
        set -- -v "$source_dir:$container_dir:rw" "$@"
    done <"$DEV_REPO_MOUNTS_FILE"
fi
# A linked worktree's git dir lives outside the tree. kas resolves includes
# from `git rev-parse --show-toplevel`, which needs that absolute path.
if [ -f "$REPO_DIR/.git" ]; then
    common_gitdir=$(git -C "$REPO_DIR" rev-parse --git-common-dir)
    case "$common_gitdir" in
        /*) ;;
        *) echo "worktree common git dir must be absolute: $common_gitdir" >&2; exit 2 ;;
    esac
    set -- -v "$common_gitdir:$common_gitdir:ro" "$@"
fi
for proxy_var in http_proxy https_proxy no_proxy all_proxy HTTP_PROXY HTTPS_PROXY NO_PROXY ALL_PROXY; do
    eval "proxy_val=\${$proxy_var:-}"
    if [ -n "$proxy_val" ]; then
        set -- -e "$proxy_var=$proxy_val" "$@"
    fi
done

# BitBake keeps one parse cache (bb_cache*.dat.<hash>, about 1 GiB) for each
# configuration hash and never removes the old ones. After the container exits,
# still under the build lock, mark the caches of the hash this run used and
# remove the others that no run has used for ONEKVM_PARSE_CACHE_DAYS days.
# BitBake rewrites a cache only when it reparses, so without the mark a cache
# in daily use would look as old as its last reparse.
prune_parse_caches() {
    [ "$ONEKVM_PARSE_CACHE_DAYS" -gt 0 ] || return 0
    case "$KAS_BUILD_DIR" in
        /work/*) cache_dir=$KAS_WORK_DIR/${KAS_BUILD_DIR#/work/}/tmp/cache ;;
        *) return 0 ;;
    esac
    [ -d "$cache_dir" ] || return 0
    keep=
    if [ -L "$cache_dir/bb_cache.dat" ]; then
        current=$(readlink "$cache_dir/bb_cache.dat") || return 1
        current_hash=${current#bb_cache.dat.}
        case "$current_hash" in
            ''|*[!0-9a-f]*) return 0 ;;
        esac
        find "$cache_dir" -maxdepth 1 -type f -name "bb_cache*.dat.$current_hash" \
            -exec touch -- {} + || return 1
        keep="*.$current_hash"
    fi
    removed=$(find "$cache_dir" -maxdepth 1 -type f -name 'bb_cache*.dat.*' \
        ! -name "${keep:-bb_cache.dat}" -mmin "+$((ONEKVM_PARSE_CACHE_DAYS * 1440))" \
        -print -delete) || return 1
    [ -z "$removed" ] || printf 'removed %s BitBake parse caches unused for %s days from %s\n' \
        "$(printf '%s\n' "$removed" | wc -l)" "$ONEKVM_PARSE_CACHE_DAYS" "$cache_dir" >&2
}

# BuildStats writes one directory per BitBake run and nothing removes them.
prune_buildstats() {
    [ "$ONEKVM_BUILDSTATS_DAYS" -gt 0 ] || return 0
    case "$KAS_BUILD_DIR" in
        /work/*) stats_dir=$KAS_WORK_DIR/${KAS_BUILD_DIR#/work/}/tmp/buildstats ;;
        *) return 0 ;;
    esac
    [ -d "$stats_dir" ] || return 0
    removed=$(find "$stats_dir" -mindepth 1 -maxdepth 1 -type d \
        -mmin "+$((ONEKVM_BUILDSTATS_DAYS * 1440))" -print -exec rm -rf -- {} +) || return 1
    [ -z "$removed" ] || printf 'removed %s buildstats runs older than %s days from %s\n' \
        "$(printf '%s\n' "$removed" | wc -l)" "$ONEKVM_BUILDSTATS_DAYS" "$stats_dir" >&2
}

# The shared sstate cache keeps every object ever written. Remove those no
# build of any machine has read for ONEKVM_SSTATE_DAYS days, with their
# signature files. The scan takes seconds, so it runs at most once a day; a
# build that still wants a removed object reruns the task.
prune_sstate() {
    [ "$ONEKVM_SSTATE_DAYS" -gt 0 ] || return 0
    sstate_dir=$KAS_WORK_DIR/sstate-cache
    stamp=$sstate_dir/.onekvm-pruned
    [ -d "$sstate_dir" ] || return 0
    [ -z "$(find "$stamp" -mmin -1440 2>/dev/null)" ] || return 0
    touch "$stamp" || return 1
    removed=$(find "$sstate_dir" -type f -name '*.tar.zst' \
        -atime "+$ONEKVM_SSTATE_DAYS" -print \
        -exec sh -c 'for object; do rm -f -- "$object" "$object.siginfo" "$object.sig"; done' sh {} +) ||
        return 1
    [ -z "$removed" ] || printf 'removed %s sstate objects unread for %s days from %s\n' \
        "$(printf '%s\n' "$removed" | wc -l)" "$ONEKVM_SSTATE_DAYS" "$sstate_dir" >&2
}

if [ "$ONEKVM_SEED_GIT_MIRRORS" = 1 ]; then
    "$SCRIPT_DIR/seed-git-mirrors.sh" "$KAS_WORK_DIR/downloads/git2" "$WORKSPACE_DIR" \
        "$COMPONENT_LOCK"
fi

# docker or podman. Unset: docker when its daemon answers, otherwise podman.
# Rootless podman keeps the caller's UID in the container, so the build owns
# the files it writes.
if [ -z "${ONEKVM_CONTAINER_ENGINE:-}" ]; then
    if command -v docker >/dev/null 2>&1 && docker info >/dev/null 2>&1; then
        ONEKVM_CONTAINER_ENGINE=docker
    elif command -v podman >/dev/null 2>&1; then
        ONEKVM_CONTAINER_ENGINE=podman
    else
        ONEKVM_CONTAINER_ENGINE=docker
    fi
fi
CONTAINER_USERNS=
CONTAINER_GROUPS=
container_user=root
container_user_id=$(id -u)
case "$ONEKVM_CONTAINER_ENGINE" in
    docker)
        if [ -c /dev/kvm ]; then
            kvm_gid=$(stat -c '%g' /dev/kvm)
            if [ "$kvm_gid" -ne 0 ]; then
                CONTAINER_GROUPS="--group-add=$kvm_gid"
            fi
        fi
        ;;
    podman)
        if [ "$container_user_id" -ne 0 ]; then
            CONTAINER_USERNS=--userns=keep-id
            if [ "$ONEKVM_MACHINE" = onekvm-qemux86-64 ] && [ -n "$KVM_DEVICE" ]; then
                # Start as the kas image's builder without gosu, which would
                # discard the host supplementary group needed by /dev/kvm.
                CONTAINER_USERNS=--userns=keep-id:uid=30000,gid=30000
                CONTAINER_GROUPS=--group-add=keep-groups
                container_user=30000:30000
                container_user_id=0  # Skip the kas entrypoint's user remapping.
            fi
        fi
        ;;
    *)
        echo "ONEKVM_CONTAINER_ENGINE must be docker or podman: $ONEKVM_CONTAINER_ENGINE" >&2
        exit 2
        ;;
esac

# kas_checkout set: the entrypoint runs `kas checkout` of that configuration
# instead of the requested command.
kas_checkout=
run_container() {
    "$ONEKVM_CONTAINER_ENGINE" run \
        --rm \
        --init \
        --pids-limit="${ONEKVM_CONTAINER_PIDS_LIMIT:--1}" \
        $CONTAINER_USERNS \
        $CONTAINER_GROUPS \
        $DOCKER_TTY \
        --user "$container_user" \
        --entrypoint /repo/scripts/kas-entrypoint.sh \
        $KVM_DEVICE \
        -e USER_ID="$container_user_id" \
        -e GROUP_ID="$(id -g)" \
        -e KAS_WORK_DIR=/work \
        -e KAS_BUILD_DIR="$KAS_BUILD_DIR" \
        -e DL_DIR=/work/downloads \
        -e SSTATE_DIR=/work/sstate-cache \
        -e ONEKVM_EDITION="$ONEKVM_EDITION" \
        -e ONEKVM_KAS_CHECKOUT="$kas_checkout" \
        -e TERM="${TERM:-xterm-256color}" \
        -v "$REPO_DIR:/repo:rw" \
        -v "$WORKSPACE_DIR:/sources:ro" \
        $KERNEL_RW_MOUNTS \
        $SOURCE_GIT_RW_MOUNTS \
        $RELEASE_GIT_MOUNTS \
        $ALTERNATE_GIT_MOUNTS \
        $DEBUG_RW_MOUNTS \
        -v "$KAS_WORK_DIR:/work:rw" \
        -v "$SIGNING_DIR:/work/signing:rw" \
        $RELEASE_RAUC_MOUNT \
        -v "$KAS_STATE_DIR/onekvm-edition.conf:/work/onekvm-edition.conf:ro" \
        --workdir /repo \
        "$@"
}

mkdir -p "$(dirname -- "$REPOS_LOCK")"
exec 7>"$REPOS_LOCK"
printf 'waiting for kas repository lock: %s\n' "$REPOS_LOCK" >&2
flock -x 7
printf 'acquired kas repository lock: %s\n' "$REPOS_LOCK" >&2
container_status=0
if [ -n "$KAS_CHECKOUT_CONFIG" ]; then
    kas_checkout=$KAS_CHECKOUT_CONFIG
    run_container "$@" || container_status=$?
    kas_checkout=
    flock -u 7
    printf 'released kas repository lock: %s\n' "$REPOS_LOCK" >&2
    if [ "$container_status" -eq 0 ]; then
        run_container "$@" || container_status=$?
    fi
else
    run_container "$@" || container_status=$?
fi
exec 7>&-
prune_parse_caches || echo "warning: could not prune BitBake parse caches of $KAS_BUILD_DIR" >&2
prune_buildstats || echo "warning: could not prune buildstats of $KAS_BUILD_DIR" >&2
prune_sstate || echo "warning: could not prune the sstate cache" >&2
exit "$container_status"
