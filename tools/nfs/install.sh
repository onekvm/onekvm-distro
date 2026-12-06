#!/bin/sh

set -eu

NFS_HOST=${NFS_HOST:-}
DEVICE_HOST=${DEVICE_HOST:-}
EXPORT_DIR=${EXPORT_DIR:-/srv/nfs/onekvm/deploy}
MOUNT_DIR=${MOUNT_DIR:-/mnt/onekvm-deploy}
LOCK_TIMEOUT=${LOCK_TIMEOUT:-600}
KEEP_STAGING=${KEEP_STAGING:-0}
RESTART_UNITS=${RESTART_UNITS:-}
force_reinstall=0

usage() {
	cat <<'EOF'
Usage: tools/nfs/install.sh [--force-reinstall] PACKAGE.ipk...

Stages packages on the NFS server, verifies them through the NanoKVM's
read-only NFS mount, and serializes opkg with a device-wide flock.
See tools/nfs/README.md for the export and mount setup.

Environment:
  NFS_HOST        NFS server SSH target, e.g. root@<nfs-server> (required)
  DEVICE_HOST     NanoKVM SSH target, e.g. root@<device> (required)
  RESTART_UNITS   Space-separated systemd units to restart after install
  KEEP_STAGING    Set to 1 to retain a successful batch on the NFS server
  LOCK_TIMEOUT    Seconds to wait for another deployment (default 600)
EOF
}

if [ "${1:-}" = "--force-reinstall" ]; then
	force_reinstall=1
	shift
fi

if [ "$#" -eq 0 ]; then
	usage >&2
	exit 2
fi

if [ -z "$NFS_HOST" ] || [ -z "$DEVICE_HOST" ]; then
	echo "NFS_HOST and DEVICE_HOST are required, e.g." \
		"NFS_HOST=root@<nfs-server> DEVICE_HOST=root@<device>" >&2
	exit 2
fi

for package in "$@"; do
	if [ ! -f "$package" ]; then
		echo "package not found: $package" >&2
		exit 1
	fi
	name=${package##*/}
	case "$name" in
		*[!A-Za-z0-9._+-]*|'')
			echo "unsafe package filename: $name" >&2
			exit 2
			;;
		*.ipk) ;;
		*)
			echo "expected an .ipk package: $name" >&2
			exit 2
			;;
	esac
done

for unit in $RESTART_UNITS; do
	case "$unit" in
		*[!A-Za-z0-9@_.:-]*|'')
			echo "unsafe systemd unit: $unit" >&2
			exit 2
			;;
	esac
done

batch="$(date -u +%Y%m%dT%H%M%SZ)-$$"
remote_batch="$EXPORT_DIR/incoming/$batch"
restart_units_arg=${RESTART_UNITS:--}

ssh "$NFS_HOST" "install -d -m 0755 '$remote_batch'"
for package in "$@"; do
	scp -q "$package" "$NFS_HOST:$remote_batch/${package##*/}"
done
ssh "$NFS_HOST" "cd '$remote_batch' && sha256sum -- *.ipk > SHA256SUMS && chmod 0644 -- *.ipk SHA256SUMS"

if ! ssh "$DEVICE_HOST" sh -s -- \
		"$batch" "$force_reinstall" "$LOCK_TIMEOUT" "$restart_units_arg" "$MOUNT_DIR" "$@" <<'DEVICE_SCRIPT'
set -eu

batch=$1
force_reinstall=$2
lock_timeout=$3
restart_units=$4
mount_dir=$5
shift 5
[ "$restart_units" = "-" ] && restart_units=
batch_dir="$mount_dir/incoming/$batch"

# Accessing the path starts mnt-onekvm\x2ddeploy.automount when configured.
if [ ! -r "$batch_dir/SHA256SUMS" ]; then
	echo "NFS deployment batch is not readable: $batch_dir" >&2
	exit 1
fi

exec 9>/run/lock/onekvm-nfs-deploy.lock
if ! flock -w "$lock_timeout" 9; then
	echo "timed out waiting for another NanoKVM deployment" >&2
	exit 75
fi

cd "$batch_dir"
sha256sum -c SHA256SUMS

package_paths=
for source_path in "$@"; do
	name=${source_path##*/}
	package_paths="$package_paths $batch_dir/$name"
done

if [ "$force_reinstall" -eq 1 ]; then
	# Filenames are restricted before upload, so intentional splitting is safe.
	# shellcheck disable=SC2086
	opkg --force-reinstall install $package_paths
else
	# shellcheck disable=SC2086
	opkg install $package_paths
fi

for unit in $restart_units; do
	systemctl restart "$unit"
done
DEVICE_SCRIPT
then
	echo "NanoKVM NFS deployment failed; retained batch: $remote_batch" >&2
	exit 1
fi

if [ "$KEEP_STAGING" -eq 1 ]; then
	echo "installed; retained batch: $remote_batch"
else
	ssh "$NFS_HOST" "rm -rf '$remote_batch'"
	echo "installed through NFS batch $batch"
fi
