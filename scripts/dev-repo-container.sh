#!/bin/sh

set -eu

request=${1:?usage: dev-repo-container.sh REQUEST_FILE}
case "$request" in
    /repo/.oe/dev-repo-request.*) ;;
    *) echo "invalid request path: $request" >&2; exit 2 ;;
esac
[ -r "$request" ] || {
    echo "development repository request does not exist: $request" >&2
    exit 2
}

recipe=$(sed -n '1p' "$request")
mode=$(sed -n '2p' "$request")
result=$(sed -n '3p' "$request")
target_name=$(sed -n '4p' "$request")

case "$recipe" in
    *[!A-Za-z0-9+_.:/-]*|'')
        echo "invalid recipe name: $recipe" >&2
        exit 2
        ;;
esac
case "$result" in
    /repo/.oe/dev-repo-result.*) ;;
    *) echo "invalid result path: $result" >&2; exit 2 ;;
esac

env_dump=$(mktemp)
trap 'rm -f "$env_dump"' EXIT HUP INT TERM
bitbake -e "$recipe" >"$env_dump"
pn=$(sed -n 's/^PN="\(.*\)"$/\1/p' "$env_dump" | tail -n 1)
case "$pn" in
    *[!A-Za-z0-9+_.-]*|'')
        echo "could not resolve a safe PN for $recipe: $pn" >&2
        exit 1
        ;;
esac

case "$mode" in
    default)
        target=/dev-repo/$pn
        ;;
    custom)
        case "$target_name" in
            ''|.|..|*/*) echo "invalid custom target name: $target_name" >&2; exit 2 ;;
        esac
        target=/dev-repo/$target_name
        ;;
    *)
        echo "invalid development repository mode: $mode" >&2
        exit 2
        ;;
esac

if [ -e "$target" ] && [ ! -d "$target" ]; then
    echo "development repository target is not a directory: $target" >&2
    exit 1
fi
if [ -d "$target" ] && [ -n "$(ls -A "$target")" ]; then
    echo "development repository target is not empty: $target" >&2
    exit 1
fi

if devtool status | sed -n 's/:.*//p' | grep -Fx "$pn" >/dev/null; then
    echo "devtool workspace already contains $pn; reset it before extracting" >&2
    exit 1
fi

mkdir -p "$target"
devtool modify "$recipe" "$target"
devtool reset --no-clean "$pn"

printf '%s\n' "$pn" >"$result"
printf 'Released %s (%s) to %s\n' "$recipe" "$pn" "$target"
