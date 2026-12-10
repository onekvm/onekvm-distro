#!/bin/sh
# Local build configuration (build.conf) and debug source selection.
#
# build.conf is an ignored INI file: [common] applies to every machine and a
# [<machine>] section overrides it key by key. See build.conf.example.
#
#   build-config.sh workspace
#   build-config.sh machine <conf>
#   build-config.sh values <conf> <machine>
#   build-config.sh debug <conf> <machine> <worktree-root> [overrides] [--dry-run]
#
# "debug" merges the debug.<repository> settings with ONEKVM_DEBUG_WORKTREES
# style overrides (repo or repo=<spec>, comma separated; overrides win) and
# prints one "repository|spec|path" line per enabled source. A spec is
# "current" (the workspace checkout as it is), a local branch, an absolute
# directory or "off". A branch that no worktree has checked out gets one
# under <worktree-root>/<repository>/<branch>; --dry-run only reports it.

set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
REPO_DIR=$(CDPATH= cd -- "$SCRIPT_DIR/.." && pwd)

die() {
    printf '%s\n' "$*" >&2
    exit 2
}

# The workspace holding the source repositories. A linked onekvm-distro
# worktree placed elsewhere, such as under .oe/, uses its main checkout's.
workspace_dir() {
    if [ -n "${ONEKVM_WORKSPACE_DIR:-}" ]; then
        printf '%s\n' "$ONEKVM_WORKSPACE_DIR"
        return
    fi
    parent=$(CDPATH= cd -- "$REPO_DIR/.." && pwd)
    if [ ! -d "$parent/onekvm-core" ] && [ -f "$REPO_DIR/.git" ]; then
        common=$(git -C "$REPO_DIR" rev-parse --path-format=absolute --git-common-dir)
        parent=$(dirname -- "$(dirname -- "$common")")
    fi
    printf '%s\n' "$parent"
}

known_machines() {
    sed -n 's/^MACHINE_KAS_\([A-Za-z0-9._-]*\)[[:space:]]*:=.*/\1/p' "$REPO_DIR/mk/machines.mk"
}

# Validate the whole file, then print "key<TAB>value" for one machine.
merged_settings() {
    conf=$1
    machine=$2
    [ -n "$conf" ] && [ -e "$conf" ] || return 0
    [ -r "$conf" ] || die "build configuration is not readable: $conf"
    awk -v machine="$machine" -v known="$(known_machines | tr '\n' ' ')" '
        function fail(message) {
            printf "%s:%d: %s\n", FILENAME, FNR, message > "/dev/stderr"
            failed = 1
            exit 2
        }
        function trim(text) {
            sub(/^[ \t]+/, "", text)
            sub(/[ \t\r]+$/, "", text)
            return text
        }
        BEGIN {
            count = split(known, names, " ")
            for (item = 1; item <= count; ++item)
                machines[names[item]] = 1
        }
        { line = trim($0) }
        line == "" || line ~ /^[#;]/ { next }
        line ~ /^\[.*\]$/ {
            section = trim(substr(line, 2, length(line) - 2))
            if (section != "common" && !(section in machines))
                fail("unknown machine section [" section "]")
            next
        }
        {
            separator = index(line, "=")
            if (!separator)
                fail("expected key = value")
            if (section == "")
                fail("setting outside a [common] or [<machine>] section")
            key = trim(substr(line, 1, separator - 1))
            value = trim(substr(line, separator + 1))
            if (key == "machine") {
                if (section != "common")
                    fail("machine can only be set in [common]")
                if (!(value in machines))
                    fail("unknown machine " value)
            } else if (key == "edition") {
                if (value != "standard" && value != "pro")
                    fail("edition must be standard or pro")
            } else if (key == "release_channel") {
                if (value != "preview" && value != "stable")
                    fail("release_channel must be preview or stable")
            } else if (key == "aic8800_local_firmware") {
                # Older build.conf files can keep this obsolete setting.
                next
            } else if (key == "component_local_mirror") {
                if (value ~ /^(yes|true|on|1)$/)
                    value = "1"
                else if (value ~ /^(no|false|off|0)$/)
                    value = ""
                else
                    fail(key " must be yes or no")
            } else if (key == "jobs" || key == "bb_number_threads" || key == "parallel_make_jobs" || key == "zstd_threads") {
                if (value !~ /^[1-9][0-9]*$/)
                    fail(key " must be a positive integer")
            } else if (key == "bb_pressure_max_memory") {
                if (value !~ /^(0|[1-9][0-9]*)$/)
                    fail(key " must be 0 or a positive integer")
            } else if (key == "rust_cache") {
                if (value ~ /^(yes|true|on|1)$/)
                    value = "1"
                else if (value ~ /^(no|false|off|0)$/)
                    value = "0"
                else
                    fail(key " must be yes or no")
            } else if (key == "rust_cache_size") {
                if (value !~ /^[1-9][0-9]*([KkMmGgTtPp]i?[Bb]?)?$/)
                    fail(key " must be a size such as 200G or 50GiB")
            } else if (key == "sstate_mirrors") {
                if (value == "off" || value == "none")
                    value = ""
                else if (value !~ /^(https?|file):\/\/[^ \t"'\''\\,;]+(,(https?|file):\/\/[^ \t"'\''\\,;]+)*$/)
                    fail(key " must be off or comma-separated http(s)/file URLs")
            } else if (key == "bb_hashserve_upstream") {
                if (value == "off" || value == "none")
                    value = ""
                else if (value !~ /^(wss?:\/\/)?[A-Za-z0-9._-]+(:[0-9]+)(\/[A-Za-z0-9._\/-]*)?$/ && value !~ /^wss?:\/\/[A-Za-z0-9._-]+(\/[A-Za-z0-9._\/-]*)?$/)
                    fail(key " must be off, host:port, or ws(s)://...")
            } else if (key ~ /^debug\.[A-Za-z0-9._-]+$/) {
                if (value == "" || value ~ /[ \t|,]/)
                    fail(key " needs current, off, a branch or an absolute path")
            } else {
                fail("unknown setting " key)
            }
            if ((section, key) in defined)
                fail(key " is set twice in [" section "]")
            defined[section, key] = 1
            if (!(key in seen)) {
                seen[key] = 1
                order[++keys] = key
            }
            if (section == "common")
                common[key] = value
            else if (section == machine)
                selected[key] = value
        }
        END {
            if (failed)
                exit 2
            for (item = 1; item <= keys; ++item) {
                key = order[item]
                if (key in selected)
                    printf "%s\t%s\n", key, selected[key]
                else if (key in common)
                    printf "%s\t%s\n", key, common[key]
            }
        }
    ' "$conf"
}

# The machine selected in [common], if any.
print_machine() {
    settings=$(merged_settings "$1" '') || exit 2
    printf '%s\n' "$settings" | awk -F '\t' '$1 == "machine" { print $2 }'
}

# One line of make-friendly "key=value" words for the scalar settings.
print_values() {
    settings=$(merged_settings "$1" "$2") || exit 2
    printf '%s\n' "$settings" | awk -F '\t' '
        $1 !~ /^debug\./ && $1 != "machine" && NF == 2 { printf "%s%s=%s", separator, $1, $2; separator = " " }
        END { print "" }
    '
}

worktree_for_branch() {
    git -C "$1" worktree list --porcelain | awk -v ref="refs/heads/$2" '
        /^worktree / { path = substr($0, 10) }
        $0 == "branch " ref { print path; exit }
    '
}

resolve_source() {
    repository=$1
    spec=$2
    note=
    case "$repository" in
        *[!A-Za-z0-9._-]*|'') die "invalid debug repository: $repository" ;;
    esac
    case "$spec" in
        current)
            path=$workspace/$repository
            [ -d "$path" ] || die "debug source does not exist: $path"
            ;;
        /*)
            path=$spec
            [ -d "$path" ] || die "debug source for $repository does not exist: $path"
            ;;
        *)
            branch=${spec#refs/heads/}
            checkout=$workspace/$repository
            git -C "$checkout" rev-parse --git-dir >/dev/null 2>&1 ||
                die "debug branch $branch needs a Git repository at $checkout"
            git check-ref-format --branch "$branch" >/dev/null 2>&1 ||
                die "invalid branch for $repository: $branch"
            git -C "$checkout" show-ref --verify --quiet "refs/heads/$branch" ||
                die "$repository has no local branch $branch"
            path=$(worktree_for_branch "$checkout" "$branch")
            if [ -n "$path" ]; then
                [ -d "$path" ] || die "the $repository worktree for $branch is missing: $path; run git -C $checkout worktree prune"
            else
                path=$worktree_root/$repository/$branch
                if [ -n "$dry_run" ]; then
                    note=' (created by the next build)'
                else
                    mkdir -p "$(dirname -- "$path")"
                    # Git can reuse an empty directory at the target path.
                    if git -C "$checkout" worktree add --quiet "$path" "$branch" >&2; then
                        printf 'created %s worktree for %s: %s\n' "$repository" "$branch" "$path" >&2
                    else
                        # Another build may have checked it out meanwhile.
                        registered_path=$(worktree_for_branch "$checkout" "$branch")
                        if [ -n "$registered_path" ]; then
                            path=$registered_path
                        elif [ -e "$path" ] || [ -L "$path" ]; then
                            die "cannot create a $repository worktree for $branch: $path is occupied; move it aside or remove it after saving any local changes"
                        else
                            die "cannot create a $repository worktree for $branch at $path"
                        fi
                    fi
                fi
            fi
            ;;
    esac
    case "$path" in
        *[[:space:]\|,*?[]*) die "debug source path must not contain spaces, '|', ',' or glob characters: $path" ;;
    esac
    printf '%s|%s|%s%s\n' "$repository" "$spec" "$path" "$note"
}

print_debug_sources() {
    conf=$1
    machine=$2
    worktree_root=$3
    overrides=$4
    settings=$(merged_settings "$conf" "$machine") || exit 2
    # Ordered "repository spec" pairs; an override replaces a configured spec.
    entries=$(printf '%s\n' "$settings" | awk -F '\t' '$1 ~ /^debug\./ { print substr($1, 7) " " $2 }')
    old_ifs=$IFS
    IFS=,
    for override in $overrides; do
        IFS=$old_ifs
        override=$(printf '%s' "$override" | tr -d '[:space:]')
        [ -n "$override" ] || continue
        case "$override" in
            *=*) repository=${override%%=*}; spec=${override#*=} ;;
            *) repository=$override; spec=current ;;
        esac
        [ -n "$spec" ] || die "empty debug source for $repository"
        entries=$(printf '%s\n' "$entries" | awk -v repository="$repository" -v spec="$spec" '
            $1 == repository { print repository " " spec; replaced = 1; next }
            NF { print }
            END { if (!replaced) print repository " " spec }
        ')
    done
    IFS=$old_ifs
    printf '%s\n' "$entries" | while read -r repository spec; do
        [ -n "$repository" ] && [ "$spec" != off ] || continue
        resolve_source "$repository" "$spec"
    done
}

command=${1:-}
[ "$#" -gt 0 ] && shift
case "$command" in
    workspace)
        workspace_dir
        ;;
    machine)
        [ "$#" -eq 1 ] || die "usage: build-config.sh machine <conf>"
        print_machine "$1"
        ;;
    values)
        [ "$#" -eq 2 ] || die "usage: build-config.sh values <conf> <machine>"
        print_values "$1" "$2"
        ;;
    debug)
        [ "$#" -ge 3 ] && [ "$#" -le 5 ] || die "usage: build-config.sh debug <conf> <machine> <worktree-root> [overrides] [--dry-run]"
        dry_run=
        if [ "${5:-}" = --dry-run ]; then
            dry_run=1
        elif [ -n "${5:-}" ]; then
            die "unknown option: $5"
        fi
        workspace=$(workspace_dir)
        print_debug_sources "$1" "$2" "$3" "${4:-}"
        ;;
    *)
        die "usage: build-config.sh workspace | machine <conf> | values <conf> <machine> | debug <conf> <machine> <worktree-root> [overrides] [--dry-run]"
        ;;
esac
