#!/bin/sh
# Print "<directory>|<repository>|<branch,...>" for each entry of
# scripts/workspace-repos that <machine> needs, or for every entry when
# <machine> is omitted or "all".
# Usage: workspace-repos.sh [machine]

set -eu

machine=${1:-all}
list=${ONEKVM_WORKSPACE_REPOS_FILE:-$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)/workspace-repos}

awk -F '|' -v machine="$machine" '
/^[[:space:]]*(#|$)/ { next }
NF != 4 || $1 == "" || $2 == "" || $3 == "" {
    printf "%s:%d: invalid entry\n", FILENAME, FNR > "/dev/stderr"
    status = 2
    exit
}
{
    wanted = machine == "all" || $3 == "*"
    count = split($3, machines, " ")
    for (i = 1; !wanted && i <= count; i++)
        wanted = machines[i] == machine
    if (wanted) {
        branches = $4
        gsub(/^[[:space:]]+|[[:space:]]+$/, "", branches)
        gsub(/[[:space:]]+/, ",", branches)
        print $1 "|" $2 "|" branches
    }
}
END { exit status }
' "$list"
