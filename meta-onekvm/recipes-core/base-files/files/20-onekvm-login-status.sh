#!/bin/bash
# /etc/profile sources this file in login shells, including BusyBox ash.
# Keep the body portable and print only for an interactive terminal.
case $- in
    *i*)
        if [ -t 1 ]; then
            (
                os_name='OneKVM OS'
                if [ -r /etc/os-release ]; then
                    . /etc/os-release
                    os_name=${PRETTY_NAME:-${NAME:-$os_name}}
                fi

                model=
                machine_json=/usr/share/onekvm/machine.json
                if [ -r "$machine_json" ]; then
                    machine=$(sed -n 's/^[[:space:]]*"machine"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p' "$machine_json")
                    vendor=$(sed -n 's/^[[:space:]]*"vendor"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p' "$machine_json")
                    name=$(sed -n 's/^[[:space:]]*"name"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p' "$machine_json")
                    variant=$(sed -n 's/^[[:space:]]*"variant"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p' "$machine_json")
                    # NanoKVM shares a machine package across its board variants.
                    # Use the same boot detection result as the Web UI, without
                    # probing hardware again during an SSH login.
                    hardware_json=/run/onekvm/hardware.json
                    if [ "$machine" = nanokvm ] && [ -r "$hardware_json" ]; then
                        detected_variant=$(sed -n 's/^[[:space:]]*"variant"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p' "$hardware_json")
                        case "$detected_variant" in
                            cube|pcie|lite) variant=$detected_variant ;;
                        esac
                    fi
                    case "$variant" in
                        [pP][cC][iI][eE]|[aA][tT][xX]) variant=PCIe ;;
                        [cC][uU][bB][eE]) variant=Cube ;;
                        [dD][eE][sS][kK]) variant=Desk ;;
                    esac
                    if [ -n "$name" ]; then
                        model=${vendor:+$vendor }$name
                        [ -z "$variant" ] || model="$model $variant"
                    fi
                fi
                if [ -z "$model" ] && [ -r /proc/device-tree/model ]; then
                    model=$(tr -d '\000' < /proc/device-tree/model)
                fi
                if [ -z "$model" ] && [ -r /usr/share/onekvm/machine ]; then
                    IFS= read -r model < /usr/share/onekvm/machine || :
                fi

                uptime_text=unknown
                if [ -r /proc/uptime ]; then
                    read -r uptime_seconds _ < /proc/uptime || :
                    uptime_seconds=${uptime_seconds%%.*}
                    if [ -n "$uptime_seconds" ]; then
                        uptime_days=$((uptime_seconds / 86400))
                        uptime_hours=$((uptime_seconds % 86400 / 3600))
                        uptime_minutes=$((uptime_seconds % 3600 / 60))
                        uptime_text="${uptime_hours}h ${uptime_minutes}m"
                        if [ "$uptime_days" -gt 0 ]; then
                            uptime_text="${uptime_days}d $uptime_text"
                        fi
                    fi
                fi

                load_average=unknown
                if [ -r /proc/loadavg ]; then
                    read -r load_average _ < /proc/loadavg || :
                    load_average=${load_average:-unknown}
                fi

                memory_usage=unknown
                if [ -r /proc/meminfo ]; then
                    memory_usage=$(awk '
                        /^MemTotal:/ { total = $2 }
                        /^MemAvailable:/ { available = $2; has_available = 1 }
                        END {
                            if (total > 0 && has_available)
                                printf "%d%%", (total - available) * 100 / total
                        }
                    ' /proc/meminfo)
                    memory_usage=${memory_usage:-unknown}
                fi

                printf '\nSystem information\n'
                printf '  OS:     %s\n' "$os_name"
                printf '  Model:  %s\n' "${model:-unknown}"
                printf '  Uptime: %s\n' "$uptime_text"
                printf '  Load:   %s\n' "$load_average"
                printf '  Memory: %s used\n' "$memory_usage"
                if [ -x /usr/bin/kvmfs ] && [ "$(id -u)" = 0 ] &&
                    grep -q ' /mnt/storage .* - f2fs ' /proc/self/mountinfo; then
                    printf '\n\033[38;2;255;214;153m%s\033[0m\n' \
                        "rootfs is read-only when idle. Run 'kvmfs rw' to edit, 'kvmfs auto' when done."
                fi
            )
        fi
        ;;
esac
