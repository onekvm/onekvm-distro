#!/bin/sh
# Stage or publish a versioned OneKVM extension package feed.
#
# Layout (example for NanoKVM):
#   preview: <dest>/preview/nanokvm/0.2.0/{main,onekvm,onekvm-extensions}/...
#   stable:  <dest>/nanokvm/0.2.0/{main,onekvm,onekvm-extensions}/...
#   plus feeds.conf.example and channel.json in the version directory.
#
# This feed contains optional extensions and dependencies. Critical system
# components are updated together through the signed sqfs system image; they
# must never be selected as a side effect of installing an extension.

set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
REPO_DIR=$(CDPATH= cd -- "$SCRIPT_DIR/.." && pwd)
OE_DIR=${OE_DIR:-$REPO_DIR/.oe}
ENV_FILE=${ENV_FILE:-$REPO_DIR/.env}

if [ -r "$ENV_FILE" ]; then
	# .env is Make configuration, not shell code: source mappings contain '|'.
	# Quote values as data and keep explicit make/CI environment overrides.
	feed_defaults=$(python3 - "$ENV_FILE" <<'PY'
import os, re, shlex, sys
for line in open(sys.argv[1]):
    match = re.fullmatch(r"\s*(?:export\s+)?([A-Za-z_]\w*)\s*=\s*(.*?)\s*", line)
    if match and match[1] not in os.environ:
        value = " ".join(shlex.split(match[2], comments=True))
        print(f"{match[1]}={shlex.quote(value)}")
PY
	) || exit 1
	eval "$feed_defaults"
fi

ONEKVM_MACHINE=${ONEKVM_MACHINE:-onekvm-nanokvm}
ACTION=${1:-stage}
shift $(( $# > 0 ? 1 : 0 )) || true

usage() {
	printf '%s\n' \
		"usage: $0 stage|publish|serve [options]" \
		"" \
		"  stage     merge deploy IPKs into the existing local versioned feed" \
		"  publish   stage optional packages, check transitions, then copy/rsync to FEED_DEST" \
		"  serve     stage (unless FEED_ROOT exists), then HTTP-serve it" \
		"" \
		"Environment:" \
		"  ONEKVM_MACHINE   machine id (default: onekvm-nanokvm)" \
		"  FEED_PRODUCT     short product folder (default: derived from machine)" \
		"  FEED_VERSION     channel version (default: DISTRO_VERSION from onekvm.conf)" \
		"  ONEKVM_RELEASE_CHANNEL  preview (default, /preview/<product>/<ver>) or stable (/<product>/<ver>)" \
		"  FEED_BASE_URL    override channel origin (default: https://pkg.onekvm.org)" \
		"  FEED_DEST        publish destination (dir, user@host:path, or rsync URL)" \
		"  FEED_ROOT        override staged root (default: .oe/feeds/<channel>/<product>/<version>)" \
		"  FEED_PORT        local serve port (default: 8080)" \
		"  OE_DIR / KAS_BUILD_DIR / DEPLOY_DIR_IPK as usual"
}

case "$ACTION" in
	-h|--help|help) usage; exit 0 ;;
	stage|publish|serve) ;;
	*) usage >&2; exit 2 ;;
esac

product_from_machine() {
	case "$1" in
		onekvm-nanokvm) printf 'nanokvm\n' ;;
		onekvm-nanokvm-pro) printf 'nanokvm-pro\n' ;;
		onekvm-nanokvm-go) printf 'nanokvm-go\n' ;;
		onekvm-picokvm) printf 'picokvm\n' ;;
		onekvm-qemux86-64) printf 'qemux86-64\n' ;;
		*) printf '%s\n' "$1" | sed 's/^onekvm-//' ;;
	esac
}

FEED_PRODUCT=${FEED_PRODUCT:-$(product_from_machine "$ONEKVM_MACHINE")}
FEED_VERSION=${FEED_VERSION:-$(
	sed -n 's/^DISTRO_VERSION *= *"\([^"]*\)".*/\1/p' \
		"$REPO_DIR/meta-onekvm/conf/distro/onekvm.conf" | head -n 1
)}
ONEKVM_RELEASE_CHANNEL=${ONEKVM_RELEASE_CHANNEL:-preview}
channel_origin=https://pkg.onekvm.org
case "$ONEKVM_RELEASE_CHANNEL" in
	preview) FEED_CHANNEL_PREFIX=preview/ ;;
	stable) FEED_CHANNEL_PREFIX= ;;
	*) echo "ONEKVM_RELEASE_CHANNEL must be preview or stable" >&2; exit 2 ;;
esac
FEED_BASE_URL=${FEED_BASE_URL:-$channel_origin}
FEED_REL_PATH=${FEED_CHANNEL_PREFIX}${FEED_PRODUCT}/${FEED_VERSION}
FEED_PORT=${FEED_PORT:-8080}

case "$FEED_PRODUCT" in
	''|*[!A-Za-z0-9._-]*) echo "invalid FEED_PRODUCT: $FEED_PRODUCT" >&2; exit 2 ;;
esac
case "$FEED_VERSION" in
	''|*[!A-Za-z0-9._+-]*) echo "invalid FEED_VERSION: $FEED_VERSION" >&2; exit 2 ;;
esac

MACHINE_BUILD_DIR_onekvm_nanokvm=/work/build
MACHINE_BUILD_DIR_onekvm_picokvm=/work/build-picokvm
MACHINE_BUILD_DIR_onekvm_nanokvm_pro=/work/build-nanokvm-pro
MACHINE_BUILD_DIR_onekvm_nanokvm_go=/work/build-nanokvm-go
MACHINE_BUILD_DIR_onekvm_qemux86_64=/work/build

# Outside the kas container, /work maps to OE_DIR.
build_dir_host() {
	key=$(printf '%s' "$ONEKVM_MACHINE" | tr '-' '_')
	case "$key" in
		onekvm_nanokvm) selected=$MACHINE_BUILD_DIR_onekvm_nanokvm ;;
		onekvm_picokvm) selected=$MACHINE_BUILD_DIR_onekvm_picokvm ;;
		onekvm_nanokvm_pro) selected=$MACHINE_BUILD_DIR_onekvm_nanokvm_pro ;;
		onekvm_nanokvm_go) selected=$MACHINE_BUILD_DIR_onekvm_nanokvm_go ;;
		onekvm_qemux86_64) selected=$MACHINE_BUILD_DIR_onekvm_qemux86_64 ;;
		*)
			echo "unsupported ONEKVM_MACHINE=$ONEKVM_MACHINE" >&2
			exit 2
			;;
	esac
	printf '%s\n' "$selected" | sed "s|^/work|$OE_DIR|"
}

BUILD_DIR=${KAS_BUILD_DIR_HOST:-$(build_dir_host)}
IPK_DIR=${DEPLOY_DIR_IPK:-$BUILD_DIR/tmp/deploy/ipk}
FEED_ROOT=${FEED_ROOT:-$OE_DIR/feeds/$ONEKVM_RELEASE_CHANNEL/$FEED_PRODUCT/$FEED_VERSION}
if [ -n "${GPG_HOME:-}" ]; then
	:
elif [ -n "${SIGNING_DIR:-}" ] || [ -n "${ONEKVM_KAS_STATE_REL:-}" ]; then
	SIGNING_DIR=${SIGNING_DIR:-$REPO_DIR/${ONEKVM_KAS_STATE_REL:-.oe/$ONEKVM_MACHINE}/signing}
	GPG_HOME=$SIGNING_DIR/gnupg-p256
elif [ -d "$OE_DIR/signing/release-p256" ]; then
	GPG_HOME=$OE_DIR/signing/release-p256
else
	SIGNING_DIR=$REPO_DIR/.oe/$ONEKVM_MACHINE/signing
	GPG_HOME=$SIGNING_DIR/gnupg-p256
fi
FEED_UID=${FEED_UID:-}

find_indexer() {
	if command -v opkg-make-index >/dev/null 2>&1; then
		command -v opkg-make-index
		return 0
	fi
	candidate=$OE_DIR/build/tmp/sysroots-components/x86_64/opkg-utils-native/usr/bin/opkg-make-index
	if [ -x "$candidate" ]; then
		printf '%s\n' "$candidate"
		return 0
	fi
	find "$BUILD_DIR/tmp/sysroots-components" "$BUILD_DIR/tmp/work" \
		-path '*/usr/bin/opkg-make-index' -type f 2>/dev/null | head -n 1
}

feed_policy=$(python3 "$SCRIPT_DIR/feed_policy.py") || exit 1
eval "$feed_policy"

is_feed_package() {
	is_system_image_package "${1%%_*}" && return 1
	is_withdrawn_package "${1%%_*}" && return 1
	# Include development libraries and static archives as well
	# as runtime IPKs, so optional on-device build tools have complete deps.
	# Apply the same policy to both deploy and retained IPKs, including legacy
	# Core/host packages. Never retain these after a partial build.
	case "$1" in
		onekvm-extension-rdp_0.1.1-r0_*.ipk) return 1 ;; # AAC preview
		*-dbg_*.ipk) return 1 ;;
		*-src_*.ipk|*-doc_*.ipk|*-ptest_*.ipk) return 1 ;;
		*.ipk) return 0 ;;
		*) return 1 ;;
	esac
}

is_extension_package() {
	case "$1" in
		onekvm-extension-*.ipk) return 0 ;;
		*) return 1 ;;
	esac
}

# Map OE deploy arch directory → public feed channel directory.
# arch=all merges into main with the tune packages.
feed_channel_dir() {
	case "$1" in
		onekvm_*) printf 'onekvm\n' ;;
		*) printf 'main\n' ;;
	esac
}

FEED_EXTENSIONS_DIR=onekvm-extensions
FEED_MAIN_DIR=main

resolve_signing_key() {
	if [ ! -d "$GPG_HOME" ]; then
		echo "missing GPG homedir $GPG_HOME (prepare signing key first)" >&2
		exit 1
	fi
	if [ -n "$FEED_UID" ]; then
		gpg --batch --homedir "$GPG_HOME" --with-colons --list-secret-keys "$FEED_UID" |
			awk -F: '$1 == "sec" { if ($3 != 256 || $4 != 19 || $17 != "nistp256") exit 1; want=1; next } want && $1 == "fpr" { print $10; found=1; want=0 } END { if (found != 1) exit 1 }' || {
			echo "OneKVM feeds require an ECDSA P-256 signing key" >&2
			exit 1
		}
		return 0
	fi
	gpg --batch --homedir "$GPG_HOME" --with-colons --list-secret-keys |
		awk -F: '$1 == "sec" { if ($3 == 256 && $4 == 19 && $17 == "nistp256") { want=1; count++ } else { bad=1 } next } want && $1 == "fpr" { fpr=$10; want=0 } END { if (bad || count != 1 || !fpr) exit 1; print fpr }' || {
		echo "OneKVM feeds require a single ECDSA P-256 signing key in $GPG_HOME (or set FEED_UID)" >&2
		exit 1
	}
}

sign_index() {
	directory=$1
	[ -f "$directory/Packages" ] || {
		echo "missing Packages index in $directory" >&2
		exit 1
	}
	signing_key=$(resolve_signing_key)
	gpg --batch --yes --homedir "$GPG_HOME" --local-user "$signing_key" \
		--digest-algo SHA256 --armor --detach-sign --output "$directory/Packages.asc" "$directory/Packages"
}

index_directory() {
	directory=$1
	(
		cd "$directory"
		# -f keeps Filename fields relative; matches OE OPKG_MAKE_INDEX_EXTRA_PARAMS.
		"$indexer" --checksum sha256 -f -p Packages .
		rm -f Packages.stamps
	)
}

# Icons + Installed-Size for extension IPKs and their companion runtime
# packages (netbird, frpc, ...), which live in main/ not onekvm-extensions/.
finalize_indexes() {
	root=$1
	python3 "$SCRIPT_DIR/enrich-extension-icons.py" "$root"
	for directory in "$root"/*; do
		[ -f "$directory/Packages" ] || continue
		(
			cd "$directory"
			gzip -n -c Packages >Packages.gz
		)
		sign_index "$directory"
	done
}

check_transition() {
	python3 "$SCRIPT_DIR/check-feed-transition.py" "$1" "$2" \
		--opkg-lib "$(dirname "$indexer")"
}

write_channel_files() {
	root=$1
	channels=$2
	has_extensions=$3
	base=${FEED_BASE_URL%/}/$FEED_REL_PATH
	{
		printf '%s\n' \
			"# Example opkg feed for $FEED_PRODUCT $FEED_VERSION" \
			"# Install as /etc/opkg/onekvm-feed.conf on devices that already run this system version." \
			"# Channels: main (tune + all), onekvm (machine), $FEED_EXTENSIONS_DIR." \
			"# Marketplace custom sources use /etc/opkg/onekvm-ext-{name}.conf (one source per file)." \
			"# Critical system components are updated only through signed sqfs system images." \
			"#"
		# Use uncompressed Packages (src), not Packages.gz (src/gz). CDN edges often
		# cache Packages.gz independently of Packages.asc; opkg then verifies the
		# decompressed gz against a newer signature and fails with Bad signature.
		# List name onekvm-metadata is required by the extension host; packages live in main/.
		printf 'src onekvm-metadata %s/%s\n' "$base" "$FEED_MAIN_DIR"
		for channel in $channels; do
			printf 'src onekvm-%s %s/%s\n' "$channel" "$base" "$channel"
		done
		if [ "$has_extensions" = 1 ]; then
			printf 'src onekvm-extensions %s/%s\n' "$base" "$FEED_EXTENSIONS_DIR"
		fi
	} >"$root/feeds.conf.example"

	{
		printf '{\n'
		printf '  "format": "onekvm-feed-channel",\n'
		printf '  "version": 1,\n'
		printf '  "product": "%s",\n' "$FEED_PRODUCT"
		printf '  "system_version": "%s",\n' "$FEED_VERSION"
		printf '  "machine": "%s",\n' "$ONEKVM_MACHINE"
		printf '  "release_channel": "%s",\n' "$ONEKVM_RELEASE_CHANNEL"
		printf '  "base_url": "%s",\n' "$base"
		printf '  "channels": ['
		first=1
		for channel in $channels; do
			if [ "$first" -eq 1 ]; then
				first=0
			else
				printf ', '
			fi
			printf '"%s"' "$channel"
		done
		printf '],\n'
		if [ "$has_extensions" = 1 ]; then
			printf '  "extensions_path": "%s",\n' "$FEED_EXTENSIONS_DIR"
		else
			printf '  "extensions_path": null,\n'
		fi
		printf '  "system_update": "sqfs",\n'
		printf '  "notes": "Optional runtime and development IPKs (no dbg/src/doc/ptest or critical system components). Public dirs are main/onekvm plus %s/. Critical components and system version changes require a signed sqfs system update."\n' "$FEED_EXTENSIONS_DIR"
		printf '}\n'
	} >"$root/channel.json"
}

stage_feed() {
	[ -d "$IPK_DIR" ] || {
		echo "missing IPK deploy directory: $IPK_DIR" >&2
		echo "build extensions first, e.g. make build extension <id> / make build image" >&2
		exit 1
	}

	indexer=$(find_indexer)
	[ -n "$indexer" ] || {
		echo "opkg-make-index not found; build any IPK once so the native tool is in the sysroot" >&2
		exit 1
	}

	tmpdir=$(mktemp -d "${TMPDIR:-/tmp}/onekvm-feed.XXXXXX")
	trap 'rm -rf "$tmpdir"' EXIT

	staged=$tmpdir/feed
	mkdir -p "$staged"
	copied=0
	metadata=0
	ext_copied=0
	channels=
	dest_ext=$staged/$FEED_EXTENSIONS_DIR
	mkdir -p "$dest_ext"

	for arch_dir in "$IPK_DIR"/*; do
		[ -d "$arch_dir" ] || continue
		arch=$(basename "$arch_dir")
		case "$arch" in
			''|*[!A-Za-z0-9._+-]*) continue ;;
		esac
		channel=$(feed_channel_dir "$arch")
		dest_arch=$staged/$channel
		mkdir -p "$dest_arch"
		arch_copied=0
		for ipk in "$arch_dir"/*.ipk; do
			[ -f "$ipk" ] || continue
			name=$(basename "$ipk")
			is_feed_package "$name" || continue
			if is_extension_package "$name"; then
				# One combined extensions feed; last write wins on identical names.
				cp --reflink=auto --sparse=always "$ipk" "$dest_ext/$name"
				ext_copied=$((ext_copied + 1))
			else
				cp --reflink=auto --sparse=always "$ipk" "$dest_arch/$name"
				arch_copied=$((arch_copied + 1))
			fi
			copied=$((copied + 1))
			case "$name" in
				onekvm-feed-metadata_*.ipk) metadata=$((metadata + 1)) ;;
			esac
		done
		if [ "$arch_copied" -eq 0 ]; then
			rmdir "$dest_arch" 2>/dev/null || true
		else
			# Defer indexing until all OE arches that map to this channel are merged.
			case " $channels " in
				*" $channel "*) ;;
				*) channels="$channels $channel" ;;
			esac
		fi
	done

	# A build directory is only a partial set of the packages published so far.
	# Retain previous IPKs so publishing an application cannot remove optional
	# tools, or select an older packagegroup merely because it was not rebuilt.
	for channel in main onekvm "$FEED_EXTENSIONS_DIR"; do
		previous=$FEED_ROOT/$channel
		[ -d "$previous" ] || continue
		retained=0
		retained_added=0
		for ipk in "$previous"/*.ipk; do
			[ -f "$ipk" ] || continue
			name=$(basename "$ipk")
			is_feed_package "$name" || continue
			mkdir -p "$staged/$channel"
			if [ ! -f "$staged/$channel/$name" ]; then
				cp --reflink=auto --sparse=always "$ipk" "$staged/$channel/$name"
				copied=$((copied + 1))
				retained_added=$((retained_added + 1))
			fi
			retained=$((retained + 1))
		done
		[ "$retained" -gt 0 ] || continue
		if [ "$channel" = "$FEED_EXTENSIONS_DIR" ]; then
			ext_copied=$((ext_copied + retained_added))
		else
			case " $channels " in
				*" $channel "*) ;;
				*) channels="$channels $channel" ;;
			esac
		fi
	done

	# Index each public channel once after merges. Sign after enrich so
	# companion Installed-Size from main/ sees extension Depends.
	indexed=
	for channel in $channels; do
		case " $indexed " in
			*" $channel "*) continue ;;
		esac
		if [ -d "$staged/$channel" ] && ls "$staged/$channel"/*.ipk >/dev/null 2>&1; then
			index_directory "$staged/$channel"
			indexed="$indexed $channel"
		fi
	done

	has_extensions=0
	if [ "$ext_copied" -eq 0 ]; then
		rmdir "$dest_ext" 2>/dev/null || rm -rf "$dest_ext"
	else
		index_directory "$dest_ext"
		has_extensions=1
	fi
	finalize_indexes "$staged"

	channels=$(printf '%s\n' $channels | LC_ALL=C sort | tr '\n' ' ')
	channels=$(printf '%s' "$channels" | sed 's/[[:space:]]*$//')

	[ "$copied" -gt 0 ] || {
		echo "no runtime packages found under $IPK_DIR" >&2
		exit 1
	}
	[ "$metadata" -gt 0 ] || {
		echo "missing onekvm-feed-metadata IPK under $IPK_DIR" >&2
		echo "build it with: make build package onekvm-feed-metadata" >&2
		exit 1
	}

	write_channel_files "$staged" "$channels" "$has_extensions"
	check_transition "$FEED_ROOT" "$staged"

	mkdir -p "$(dirname "$FEED_ROOT")"
	rm -rf "$FEED_ROOT"
	mkdir -p "$(dirname "$FEED_ROOT")"
	mv "$staged" "$FEED_ROOT"
	rmdir "$tmpdir"
	trap - EXIT

	printf 'staged feed: %s\n' "$FEED_ROOT"
	printf 'product=%s version=%s packages=%s channels=%s extensions=%s\n' \
		"$FEED_PRODUCT" "$FEED_VERSION" "$copied" "$channels" "$ext_copied"
	printf 'example feed config: %s/feeds.conf.example\n' "$FEED_ROOT"
}

fetch_http_baseline() {
	base_url=$1
	target_dir=$2
	for channel in main onekvm "$FEED_EXTENSIONS_DIR"; do
		url=$base_url/$channel/Packages
		out=$target_dir/$channel/Packages
		mkdir -p "$target_dir/$channel"
		http_code=$(curl -sS -o "$out.tmp" -w '%{http_code}' --max-time 20 "$url") || {
			rm -f "$out.tmp"
			echo "failed to read remote feed baseline from $url" >&2
			return 1
		}
		case "$http_code" in
			200)
				mv "$out.tmp" "$out"
				;;
			404)
				rm -f "$out.tmp"
				rmdir "$target_dir/$channel" 2>/dev/null || true
				;;
			*)
				rm -f "$out.tmp"
				echo "unexpected HTTP $http_code reading remote feed baseline from $url" >&2
				return 1
				;;
		esac
	done
}

publish_feed() {
	stage_feed
	[ -n "${FEED_DEST:-}" ] || {
		echo "FEED_DEST is required for publish (directory or rsync destination)" >&2
		exit 2
	}
	case "$FEED_DEST" in
		*://*|*:*)
			case "$FEED_DEST" in
				*://*) remote_dest=${FEED_DEST%/}/$FEED_REL_PATH ;;
				*:) remote_dest=${FEED_DEST}$FEED_REL_PATH ;;
				*:/) remote_dest=${FEED_DEST}$FEED_REL_PATH ;;
				*) remote_dest=${FEED_DEST%/}/$FEED_REL_PATH ;;
			esac
			# Create channel/product/version via rsync --mkpath so rrsync-restricted
			# accounts work without requiring shell execution over SSH.
			baseline=$(mktemp -d "${TMPDIR:-/tmp}/onekvm-feed-baseline.XXXXXX")
			empty_dir=$(mktemp -d "${TMPDIR:-/tmp}/onekvm-feed-empty.XXXXXX")
			rsync_err=$baseline/.rsync.err
			trap 'rm -rf "$baseline" "$empty_dir"' EXIT
			rsync -a --mkpath --chmod=Du=rwx,Dg=rx,Do=rx "$empty_dir/" "$remote_dest/"
			# Check the actual destination as well: a fresh checkout may have no
			# local feed history. Write-only rrsync servers reject rsync reads, so
			# fall back to fetching the public HTTPS Packages indexes from FEED_BASE_URL.
			if ! rsync -a --include='*/' --include='*/Packages' --exclude='*' \
				"$remote_dest/" "$baseline/" 2>"$rsync_err"; then
				if grep -qi 'write-only server' "$rsync_err"; then
					fetch_http_baseline "${FEED_BASE_URL%/}/$FEED_REL_PATH" "$baseline"
				else
					cat "$rsync_err" >&2
					exit 1
				fi
			fi
			rm -f "$rsync_err"
			check_transition "$baseline" "$FEED_ROOT"
			rsync -a --delete --chmod=Du=rwx,Dg=rx,Do=rx,Fu=rw,Fg=r,Fo=r \
				"$FEED_ROOT"/ "$remote_dest/"
			rm -rf "$baseline" "$empty_dir"
			trap - EXIT
			;;
		*)
			dest=$FEED_DEST/$FEED_REL_PATH
			mkdir -p "$dest"
			check_transition "$dest" "$FEED_ROOT"
			rsync -a --delete "$FEED_ROOT"/ "$dest/"
			;;
	esac
	printf 'published feed: %s/%s\n' "${FEED_DEST%/}" "$FEED_REL_PATH"
}

serve_feed() {
	if [ ! -d "$FEED_ROOT" ]; then
		stage_feed
	fi
	if [ -n "$FEED_CHANNEL_PREFIX" ]; then
		serve_root=$(CDPATH= cd -- "$FEED_ROOT/../../.." && pwd)
	else
		serve_root=$(CDPATH= cd -- "$FEED_ROOT/../.." && pwd)
	fi
	printf 'serving %s on http://0.0.0.0:%s/%s/\n' \
		"$serve_root" "$FEED_PORT" "$FEED_REL_PATH"
	printf 'point a device feed at http://<host>:%s/%s/<arch>\n' \
		"$FEED_PORT" "$FEED_REL_PATH"
	cd "$serve_root"
	exec python3 -m http.server "$FEED_PORT" --bind 0.0.0.0
}

case "$ACTION" in
	stage) stage_feed ;;
	publish) publish_feed ;;
	serve) serve_feed ;;
esac
