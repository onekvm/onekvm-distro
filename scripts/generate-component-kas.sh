#!/bin/sh

set -eu

lock_file=${1:?component lock path is required}
output_file=${2:?output kas path is required}
mirror_local=${3:-}
debug_worktrees=${4:-}

[ -r "$lock_file" ] || {
    echo "component lock is not readable: $lock_file" >&2
    exit 1
}

line_number=0
while IFS='|' read -r key repository url commit layer recipes branch extra; do
    line_number=$((line_number + 1))
    case "$key" in
        ''|'#'*) continue ;;
    esac
    if [ -n "$extra" ] || [ -z "$repository" ] || [ -z "$url" ] || \
       [ -z "$commit" ] || [ -z "$layer" ] || [ -z "$recipes" ]; then
        echo "$lock_file:$line_number: invalid component record" >&2
        exit 2
    fi
    case "$key" in *[!a-z0-9-]*) echo "$lock_file:$line_number: invalid key: $key" >&2; exit 2;; esac
    case "$repository" in *[!A-Za-z0-9._-]*) echo "$lock_file:$line_number: invalid repository: $repository" >&2; exit 2;; esac
    case "$layer" in *[!A-Za-z0-9._/-]*) echo "$lock_file:$line_number: invalid layer: $layer" >&2; exit 2;; esac
    if [ -n "$branch" ]; then
        case "$branch" in
            *[!A-Za-z0-9._/-]*) echo "$lock_file:$line_number: invalid branch: $branch" >&2; exit 2 ;;
        esac
        git check-ref-format "refs/heads/$branch" || {
            echo "$lock_file:$line_number: invalid branch: $branch" >&2
            exit 2
        }
        case "$url" in
            https://*) ;;
            *) echo "$lock_file:$line_number: branch overrides require an HTTPS repository" >&2; exit 2 ;;
        esac
    fi
    case "$commit" in
        *[!0-9a-f]*|'') echo "$lock_file:$line_number: invalid commit: $commit" >&2; exit 2;;
    esac
    [ "${#commit}" -eq 40 ] || {
        echo "$lock_file:$line_number: commit must contain 40 hex digits" >&2
        exit 2
    }
done <"$lock_file"

output_tmp="$output_file.tmp.$$"
awk -F '|' -v mirror_local="$mirror_local" -v debug_worktrees="$debug_worktrees" '
function is_debug(repository, normalized) {
    normalized = "," debug_worktrees ","
    gsub(/[[:space:]]+/, "", normalized)
    return index(normalized, "," repository ",") != 0
}
function local_source(repository) {
    return "git:///sources/" repository ";protocol=file;nobranch=1"
}
function write_recipe_mirror(recipe, repository, branch) {
    print "    ONEKVM_COMPONENT_GIT_URI:pn-" recipe " = \"git:///sources/" \
        repository ";protocol=file;branch=" branch "\""
}
BEGIN {
    print "header:"
    print "  version: 21"
    print ""
}
/^[[:space:]]*(#|$)/ { next }
{
    key = $1
    repository = $2
    url = $3
    commit = $4
    layer = $5
    branch = $7
    debug = is_debug(repository)
    use_local = mirror_local != "" || debug || url == "file:///sources/" repository
    # Debug layers are mounted from the workspace and need no kas checkout.
    if (!debug) {
        if (!have_repos)
            print "repos:"
        have_repos = 1
        print "  " repository ":"
        print "    url: " (use_local ? "file:///sources/" repository : url)
        if (!use_local && branch != "")
            print "    branch: " branch
        print "    commit: " commit
        print "    layers:"
        print "      " layer ":"
    }
    keys[key] = key
    repositories[key] = repository
    commits[key] = commit
    layers[key] = layer
    recipe_lists[key] = $6
    if (use_local)
        sources[key] = local_source(repository)
    else if (branch != "")
        sources[key] = "git://" substr(url, 9) ";protocol=https;branch=" branch
    debug_layers[key] = debug
    order[++count] = key
}
END {
    if (!have_repos)
        print "repos: {}"
    print ""
    print "local_conf_header:"
    print "  onekvm-component-lock: |"
    for (item = 1; item <= count; ++item) {
        key = order[item]
        recipe_count = split(recipe_lists[key], recipes, ",")
        for (recipe = 1; recipe <= recipe_count; ++recipe) {
            print "    ONEKVM_COMPONENT_SRCREV:pn-" recipes[recipe] " = \"" commits[key] "\""
            if (sources[key] != "")
                print "    ONEKVM_COMPONENT_GIT_URI:pn-" recipes[recipe] " = \"" sources[key] "\""
        }
        # Mirror separately fetched dependencies while keeping their recipe pins.
        if (mirror_local != "" && key == "video-soph-mmf")
            write_recipe_mirror("onekvm-video-soph-mmf-modules", "osdrv-sg200x", "sg200x-dev")
    }
    # The x86 acceptance runner has a local checkout with the pinned UI commit.
    # It may be on a release branch, so use the recipe pin without a branch check.
    if (mirror_local != "" && !is_debug("onekvm-ui"))
        print "    ONEKVM_COMPONENT_GIT_URI:pn-onekvm-ui:onekvm-qemux86-64 = \"" local_source("onekvm-ui") "\""
    # Contributed Apps can build the screen SDK without loading the device layer.
    if (mirror_local != "" && !("screen-display-device" in repositories))
        print "    ONEKVM_COMPONENT_GIT_URI:pn-onekvm-screen-ui-native = \"" local_source("onekvm-screen-display") "\""
    have_debug = 0
    for (item = 1; item <= count; ++item) {
        key = order[item]
        if (debug_layers[key])
            have_debug = 1
    }
    if (have_debug) {
        print ""
        print "bblayers_conf_header:"
        print "  onekvm-component-worktrees: |"
        for (item = 1; item <= count; ++item) {
            key = order[item]
            if (debug_layers[key])
                print "    BBLAYERS:append = \" /sources/" repositories[key] "/" layers[key] "\""
        }
    }
}
' "$lock_file" >"$output_tmp"
mv "$output_tmp" "$output_file"
