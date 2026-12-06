#!/bin/sh

set -eu

action=${1:?usage: dev-repo.sh create|list|reset}
repo_dir=${ONEKVM_REPO_DIR:?ONEKVM_REPO_DIR is required}
env_file=${ONEKVM_ENV_FILE:-$repo_dir/.env}
oe_dir=${ONEKVM_OE_DIR:-$repo_dir/.oe}
recipe=${ONEKVM_DEV_RECIPE:-virtual/kernel}

mapping_payload() {
    sed -n 's/^ONEKVM_DEV_REPO_[A-Za-z0-9_]*=//p' "$env_file"
}

case "$action" in
    list)
        if [ ! -r "$env_file" ] || ! mapping_payload | grep . >/dev/null; then
            echo "No development repositories are enabled."
            exit 0
        fi
        printf '%-32s %-24s %s\n' RECIPE REQUESTED PATH
        mapping_payload | awk -F '|' 'NF == 3 { printf "%-32s %-24s %s\n", $1, $2, $3 }'
        exit 0
        ;;
    reset)
        [ -r "$env_file" ] || {
            echo "no development repository mapping for $recipe" >&2
            exit 1
        }
        env_tmp=$(mktemp "$env_file.tmp.XXXXXX")
        trap 'rm -f "$env_tmp"' EXIT HUP INT TERM
        awk -v requested="$recipe" '
            /^ONEKVM_DEV_REPO_[A-Za-z0-9_]*=/ {
                payload = $0
                sub(/^[^=]*=/, "", payload)
                count = split(payload, fields, "|")
                if (count == 3 && (fields[1] == requested || fields[2] == requested))
                    next
            }
            { print }
        ' "$env_file" >"$env_tmp"
        if cmp -s "$env_file" "$env_tmp"; then
            echo "no development repository mapping for $recipe" >&2
            exit 1
        fi
        mv "$env_tmp" "$env_file"
        trap - EXIT HUP INT TERM
        printf 'Disabled development repository mapping for %s; source files were kept.\n' "$recipe"
        exit 0
        ;;
    create) ;;
    *) echo "unknown action: $action" >&2; exit 2 ;;
esac

kas=${ONEKVM_KAS:?ONEKVM_KAS is required}
kas_config=${ONEKVM_KAS_CONFIG:?ONEKVM_KAS_CONFIG is required}
kas_build_dir=${ONEKVM_KAS_BUILD_DIR:?ONEKVM_KAS_BUILD_DIR is required}
requested_dir=${ONEKVM_DEV_DIR:-}

case "$recipe" in
    *[!A-Za-z0-9+_.:/-]*|'')
        echo "invalid recipe name: $recipe" >&2
        exit 2
        ;;
esac

mkdir -p "$oe_dir"
if [ -n "$requested_dir" ]; then
    case "$requested_dir" in
        /*) target=$requested_dir ;;
        *) target=$repo_dir/$requested_dir ;;
    esac
    mkdir -p "$target"
    target=$(CDPATH= cd -- "$target" && pwd -P)
    mode=custom
    target_name=$(basename -- "$target")
    mount_path=$(dirname -- "$target")
else
    mount_path=$oe_dir/dev-sources
    mkdir -p "$mount_path"
    mount_path=$(CDPATH= cd -- "$mount_path" && pwd -P)
    mode=default
    target_name=
fi

case "$mount_path" in
    *'#'*|*'|'*|*'$'*|*'\'*|*':'*)
        echo "development repository path contains an unsupported character (#, |, $, \\ or :): $mount_path" >&2
        exit 2
        ;;
esac

request=$oe_dir/dev-repo-request.$$
result=$oe_dir/dev-repo-result.$$
trap 'rm -f "$request" "$result"' EXIT HUP INT TERM
printf '%s\n%s\n%s\n%s\n' \
    "$recipe" "$mode" "/repo/.oe/$(basename "$result")" "$target_name" >"$request"
container_command="/bin/sh /repo/scripts/dev-repo-container.sh /repo/.oe/$(basename "$request")"
ONEKVM_DISABLE_DEV_REPOS=1 \
ONEKVM_DEV_REPO_HOST_PATH="$mount_path" \
KAS_BUILD_DIR="$kas_build_dir" \
    "$kas" shell "$kas_config" \
    -c "$container_command"

[ -s "$result" ] || {
    echo "development repository extraction did not return a recipe name" >&2
    exit 1
}
pn=$(sed -n '1p' "$result")
case "$pn" in
    *[!A-Za-z0-9+_.-]*|'') echo "invalid resolved recipe name: $pn" >&2; exit 1 ;;
esac

if [ "$mode" = default ]; then
    target=$mount_path/$pn
fi

key=$(printf '%s' "$pn" | tr -c 'A-Za-z0-9_' '_')
mapping_key=ONEKVM_DEV_REPO_$key
payload=$pn\|$recipe\|$target

mkdir -p "$(dirname -- "$env_file")"
env_tmp=$(mktemp "$env_file.tmp.XXXXXX")
trap 'rm -f "$request" "$result" "$env_tmp"' EXIT HUP INT TERM
if [ -r "$env_file" ]; then
    sed "/^${mapping_key}=/d" "$env_file" >"$env_tmp"
fi
printf '%s=%s\n' "$mapping_key" "$payload" >>"$env_tmp"
mv "$env_tmp" "$env_file"
rm -f "$request" "$result"
trap - EXIT HUP INT TERM

printf 'Enabled development repository: %s -> %s\n' "$pn" "$target"
printf 'Mapping saved in %s (%s).\n' "$env_file" "$mapping_key"
