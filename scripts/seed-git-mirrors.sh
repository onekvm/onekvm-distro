#!/bin/sh
# Bring BitBake's download mirrors of OneKVM's GitHub repositories up to the
# local checkouts in the workspace, so commits that are already here are not
# fetched from GitHub again. A mirror branch only moves forward to the local
# branch of the same name. Branches that diverged and repositories without a
# local checkout are left for BitBake to fetch, and BitBake still checks the
# pinned commit against the mirror.
#
# A component in the lock file that has no mirror yet, such as a private
# repository the container cannot fetch, gets one from its local checkout
# when that checkout has the pinned commit.
#
# Usage: seed-git-mirrors.sh <DL_DIR/git2> <workspace> [<components.lock>]

set -u

usage='usage: seed-git-mirrors.sh <DL_DIR/git2> <workspace> [<components.lock>]'
git2=${1:?$usage}
workspace=${2:?$usage}
lock_file=${3:-}

# BitBake's fetcher holds <mirror>.lock while it creates or updates a mirror.
lock_mirror() {
    exec 7>"$1.lock" && flock -w 300 7
}

created=
if [ -n "$lock_file" ] && [ -r "$lock_file" ]; then
    while IFS='|' read -r key repository url commit rest; do
        case "$key" in ''|'#'*) continue ;; esac
        case "$url" in https://github.com/onekvm/*.git) ;; *) continue ;; esac
        name=${url#https://github.com/onekvm/}
        name=${name%.git}
        mirror=$git2/github.com.onekvm.$name.git
        source=$workspace/$name
        [ ! -e "$mirror" ] && [ -e "$source/.git" ] || continue
        git -C "$source" cat-file -e "$commit^{commit}" 2>/dev/null || continue
        mkdir -p "$git2" && lock_mirror "$mirror" || continue
        if [ ! -e "$mirror" ]; then
            partial=$mirror.seed.$$
            rm -rf "$partial"
            if git init -q --bare "$partial" &&
               git -C "$partial" remote add --mirror=fetch origin "$url" &&
               git -C "$partial" fetch --quiet --no-tags --no-write-fetch-head "$source" \
                   'refs/heads/*:refs/heads/*' 'refs/tags/*:refs/tags/*' >/dev/null 2>&1 &&
               mv "$partial" "$mirror"; then
                created="$created $name"
            else
                rm -rf "$partial"
            fi
        fi
        exec 7>&-
    done <"$lock_file"
fi

updated=
for mirror in "$git2"/github.com.onekvm.*.git; do
    [ -d "$mirror" ] || continue
    repository=${mirror##*/github.com.onekvm.}
    repository=${repository%.git}
    source=$workspace/$repository
    [ -e "$source/.git" ] || continue

    refspecs=
    for ref in $(git -C "$mirror" for-each-ref --format='%(refname)' refs/heads/); do
        commit=$(git -C "$source" rev-parse -q --verify "$ref^{commit}") || continue
        git -C "$mirror" merge-base --is-ancestor "$commit" "$ref" 2>/dev/null && continue
        refspecs="$refspecs $ref:$ref"
    done
    [ -n "$refspecs" ] || continue

    lock_mirror "$mirror" || continue
    before=$(git -C "$mirror" for-each-ref --format='%(objectname)' refs/heads/)
    # A branch that cannot fast-forward is rejected; the others still move.
    # shellcheck disable=SC2086
    git -C "$mirror" fetch --quiet --no-tags --no-write-fetch-head "$source" $refspecs \
        >/dev/null 2>&1
    [ "$(git -C "$mirror" for-each-ref --format='%(objectname)' refs/heads/)" = "$before" ] ||
        updated="$updated $repository"
    exec 7>&-
done

[ -z "$created" ] || printf 'created download mirrors from local checkouts:%s\n' "$created" >&2
[ -z "$updated" ] || printf 'updated download mirrors from local checkouts:%s\n' "$updated" >&2
exit 0
