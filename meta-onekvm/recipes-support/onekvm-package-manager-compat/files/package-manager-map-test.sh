#!/bin/sh

set -eu

script_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
helper=$script_dir/package-manager-map
test_dir=$(mktemp -d)
trap 'rm -rf "$test_dir"' EXIT HUP INT TERM

cat >"$test_dir/opkg" <<'EOF'
#!/bin/sh
printf '%s\n' "$@"
EOF
chmod +x "$test_dir/opkg"

for frontend in apt apt-get dnf yum; do
    ln -s "$helper" "$test_dir/$frontend"
done

assert_output() {
    expected=$1
    shift
    actual=$(ONEKVM_OPKG="$test_dir/opkg" "$@" 2>"$test_dir/stderr")
    [ "$actual" = "$expected" ] || {
        echo "unexpected mapping for $*" >&2
        printf 'expected:\n%s\nactual:\n%s\n' "$expected" "$actual" >&2
        exit 1
    }
    grep -q "^WARNING: ${1##*/} is mapped to opkg on OneKVM" "$test_dir/stderr"
    [ "$(wc -l <"$test_dir/stderr")" -eq 2 ]
}

assert_output '--no-install-recommends
install
demo
extra' "$test_dir/apt" -y install demo extra --no-install-recommends

assert_output 'list-installed' "$test_dir/apt-get" list --installed

assert_output 'dist-upgrade' "$test_dir/apt" full-upgrade

assert_output '--verbosity=0
--force-reinstall
install
demo' "$test_dir/dnf" -q reinstall demo

assert_output 'list-upgradable' "$test_dir/yum" list updates

assert_output 'clean' "$test_dir/yum" clean all

if ONEKVM_OPKG="$test_dir/opkg" "$test_dir/apt" source demo \
    >"$test_dir/stdout" 2>"$test_dir/stderr"; then
    echo "unsupported apt operation unexpectedly succeeded" >&2
    exit 1
fi
grep -q '^WARNING: apt is mapped to opkg on OneKVM' "$test_dir/stderr"
grep -q '^apt: unsupported compatibility operation: source$' "$test_dir/stderr"

(unset NO_COLOR
 CLICOLOR_FORCE=1 ONEKVM_OPKG="$test_dir/opkg" "$test_dir/apt" list \
    >"$test_dir/stdout" 2>"$test_dir/stderr")
escape=$(printf '\033')
grep -qF "${escape}[1;33mWARNING:${escape}[0m apt is mapped" \
    "$test_dir/stderr"

NO_COLOR=1 CLICOLOR_FORCE=1 ONEKVM_OPKG="$test_dir/opkg" "$test_dir/apt" list \
    >"$test_dir/stdout" 2>"$test_dir/stderr"
grep -q '^WARNING: apt is mapped' "$test_dir/stderr"

echo "package-manager-map tests passed"
