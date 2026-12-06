#!/bin/sh
set -eu

# Clone the source repositories that recipes fetch from the workspace
# (scripts/workspace-repos) and create the local branches they use.
# Other OneKVM components are fetched from GitHub at their pinned commits.
# onekvm-core and meta-onekvm-private are private; without them the build
# uses the prebuilt Core (docs/en/core-prebuilt.md).
# Usage: ./scripts/init-all.sh [workspace [machine]]
#   machine: clone only what that machine needs (default: every machine).

script_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
workspace=${1:-.}
machine=${2:-all}
org=${ONEKVM_GITHUB_URL:-https://github.com/onekvm}

if [ ! -d "$workspace" ]; then
    echo "workspace does not exist: $workspace" >&2
    exit 1
fi

entries=$("$script_dir/workspace-repos.sh" "$machine")

echo "OneKVM OpenEmbedded source workspace: $(cd "$workspace" && pwd)"
cd "$workspace"

count=0
for entry in $entries; do
    directory=${entry%%|*}
    rest=${entry#*|}
    repository=${rest%%|*}
    branches=$(printf '%s' "${rest#*|}" | tr ',' ' ')
    count=$((count + 1))
    if [ -d "$directory/.git" ]; then
        echo "  [skip] $directory"
    elif [ -e "$directory" ]; then
        echo "  [error] $directory exists but is not a Git repository" >&2
        exit 1
    else
        echo "  [clone] $directory ($org/$repository)"
        git clone "$org/$repository.git" "$directory"
    fi
    # Recipes fetch these branches from the local checkout.
    for branch in $branches; do
        git -C "$directory" rev-parse -q --verify "refs/heads/$branch" >/dev/null && continue
        if git -C "$directory" rev-parse -q --verify "refs/remotes/origin/$branch" >/dev/null; then
            git -C "$directory" branch -q --track "$branch" "origin/$branch"
            echo "  [branch] $directory $branch"
        else
            echo "  [error] $directory has no branch $branch" >&2
            exit 1
        fi
    done
done

echo "Source repositories ready: $count"
