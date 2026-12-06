#!/bin/sh

set -eu

if [ "$#" -ne 1 ]; then
    echo "usage: $0 root@<device>" >&2
    exit 2
fi
target=$1

ssh -o BatchMode=yes -o ConnectTimeout=8 "$target" 'sh -s' <<'REMOTE'
set -eu

unit_memory() {
    unit=$1
    active=$(systemctl show "$unit" -p ActiveState --value 2>/dev/null || true)
    current=$(systemctl show "$unit" -p MemoryCurrent --value 2>/dev/null || true)
    pid=$(systemctl show "$unit" -p MainPID --value 2>/dev/null || true)
    control_group=$(systemctl show "$unit" -p ControlGroup --value 2>/dev/null || true)
    if [ "$unit" = init.scope ]; then
        pid=1
    fi
    case "$current" in
        ''|'[not set]') current=0 ;;
    esac
    case "$pid" in
        ''|0|'[not set]') anon=0; file=0 ;;
        *)
            anon=$(sed -n 's/^RssAnon:[[:space:]]*\([0-9]*\).*/\1/p' "/proc/$pid/status" 2>/dev/null || true)
            file=$(sed -n 's/^RssFile:[[:space:]]*\([0-9]*\).*/\1/p' "/proc/$pid/status" 2>/dev/null || true)
            anon=${anon:-0}
            file=${file:-0}
            ;;
    esac
    cgroup_anon=0
    cgroup_file=0
    inactive_file=0
    memory_stat=/sys/fs/cgroup${control_group}/memory.stat
    if [ -n "$control_group" ] && [ -r "$memory_stat" ]; then
        cgroup_anon=$(sed -n 's/^anon //p' "$memory_stat")
        cgroup_file=$(sed -n 's/^file //p' "$memory_stat")
        inactive_file=$(sed -n 's/^inactive_file //p' "$memory_stat")
        cgroup_anon=${cgroup_anon:-0}
        cgroup_file=${cgroup_file:-0}
        inactive_file=${inactive_file:-0}
    fi
    printf '%-42s %8s %10s %10s %10s %10s %10s %8s\n' \
        "$unit" "$active" "$current" "$cgroup_anon" "$cgroup_file" \
        "$inactive_file" "$anon" "$file"
}

printf '%-42s %8s %10s %10s %10s %10s %10s %8s\n' \
    UNIT STATE CGROUP_B CG_ANON_B CG_FILE_B INACTIVE_B RSS_ANON_KB RSS_FILE_KB
unit_memory init.scope
for unit in \
    systemd-journald.service \
    systemd-networkd.service \
    systemd-resolved.service \
    systemd-timesyncd.service \
    rauc.service \
    onekvm.service \
    onekvm-extension-host.service \
    onekvm-device-gpio-atx.service; do
    unit_memory "$unit"
done

printf '\nMemAvailable: '
sed -n 's/^MemAvailable:[[:space:]]*//p' /proc/meminfo
printf 'systemd disk: '
du -sh /usr/lib/systemd 2>/dev/null | awk '{print $1}'
REMOTE
