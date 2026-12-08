#!/bin/sh
# Stage or publish a versioned OneKVM package feed with separated CPU-arch and target trees.
#
# Layout under <dest>/<channel-prefix><version>/ (preview/0.2.0 or 0.2.0):
#   packages/all/                      # arch=all packages (onekvm-feed-metadata, allarch extensions)
#   packages/<arch>/main/              # CPU-arch runtime libraries & clients
#   packages/<arch>/extensions/        # CPU-arch onekvm-extension-* packages
#   targets/<product>/                 # MACHINE_ARCH packages (kernel modules, board extensions)
#   targets/<product>/feeds.conf.example
#   targets/<product>/channel.json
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
		"  FEED_ARCH        CPU package architecture (default: derived from machine)" \
		"  FEED_VERSION     channel version (default: DISTRO_VERSION from onekvm.conf)" \
		"  ONEKVM_RELEASE_CHANNEL  preview (default, /preview/<ver>) or stable (/<ver>)" \
		"  FEED_BASE_URL    override channel origin (default: https://pkg.onekvm.org)" \
		"  FEED_DEST        publish destination (dir, user@host:path, or rsync URL)" \
		"  FEED_ROOT        override staged version root (default: .oe/feeds/<channel>/<version>)" \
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

arch_from_machine() {
	case "$1" in
		onekvm-nanokvm) printf 'riscv64_c906\n' ;;
		onekvm-nanokvm-pro|onekvm-nanokvm-go) printf 'aarch64_cortex-a53\n' ;;
		onekvm-picokvm) printf 'arm_cortex-a7t2hf-neon-vfpv4\n' ;;
		onekvm-qemux86-64) printf 'x86_64_generic-v3\n' ;;
		*)
			echo "unsupported ONEKVM_MACHINE=$1 (set FEED_ARCH explicitly)" >&2
			exit 2
			;;
	esac
}

FEED_PRODUCT=${FEED_PRODUCT:-$(product_from_machine "$ONEKVM_MACHINE")}
FEED_ARCH=${FEED_ARCH:-$(arch_from_machine "$ONEKVM_MACHINE")}
FEED_MACHINE_ARCH=${FEED_MACHINE_ARCH:-$(printf '%s' "$ONEKVM_MACHINE" | tr '-' '_')}
FEED_INCLUDE_EXTENSIONS=${FEED_INCLUDE_EXTENSIONS:-1}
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
FEED_REL_PATH=${FEED_CHANNEL_PREFIX}${FEED_VERSION}
FEED_PORT=${FEED_PORT:-8080}

case "$FEED_PRODUCT" in
	''|*[!A-Za-z0-9._-]*) echo "invalid FEED_PRODUCT: $FEED_PRODUCT" >&2; exit 2 ;;
esac
case "$FEED_ARCH" in
	''|*[!A-Za-z0-9._+-]*) echo "invalid FEED_ARCH: $FEED_ARCH" >&2; exit 2 ;;
esac
case "$FEED_VERSION" in
	''|*[!A-Za-z0-9._+-]*) echo "invalid FEED_VERSION: $FEED_VERSION" >&2; exit 2 ;;
esac

MACHINE_BUILD_DIR_onekvm_nanokvm=/work/build
MACHINE_BUILD_DIR_onekvm_picokvm=/work/build-picokvm
MACHINE_BUILD_DIR_onekvm_nanokvm_pro=/work/build-nanokvm-pro
MACHINE_BUILD_DIR_onekvm_nanokvm_go=/work/build-nanokvm-go
MACHINE_BUILD_DIR_onekvm_qemux86_64=/work/build-qemux86-64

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
FEED_ROOT=${FEED_ROOT:-$OE_DIR/feeds/$ONEKVM_RELEASE_CHANNEL/$FEED_VERSION}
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

SUBTREE_ALL=packages/all
SUBTREE_MAIN=packages/$FEED_ARCH/main
SUBTREE_EXT=packages/$FEED_ARCH/extensions
SUBTREE_TARGET=targets/$FEED_PRODUCT
MACHINE_SUBTREES="$SUBTREE_ALL $SUBTREE_MAIN $SUBTREE_EXT $SUBTREE_TARGET"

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
	case "$1" in
		*.debug[0-9][0-9][0-9][0-9]*) return 1 ;;
		onekvm-extension-rdp_0.1.1-r0_*.ipk) return 1 ;; # AAC preview
		*-dbg_*.ipk) return 1 ;;
		*-src_*.ipk|*-doc_*.ipk|*-ptest_*.ipk) return 1 ;;
		*.ipk)
			if [ "$FEED_INCLUDE_EXTENSIONS" = "0" ] && is_extension_package "$1"; then
				return 1
			fi
			return 0
			;;
		*) return 1 ;;
	esac
}

is_extension_package() {
	case "$1" in
		onekvm-extension-*.ipk) return 0 ;;
		*) return 1 ;;
	esac
}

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
		"$indexer" --checksum sha256 -f -p Packages .
		rm -f Packages.stamps
	)
}

finalize_indexes() {
	root=$1
	python3 "$SCRIPT_DIR/enrich-extension-icons.py" "$root"
	for subtree in $MACHINE_SUBTREES; do
		directory=$root/$subtree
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
	target_dir=$root/$SUBTREE_TARGET
	mkdir -p "$target_dir"
	base=${FEED_BASE_URL%/}/$FEED_REL_PATH
	{
		printf '%s\n' \
			"# Example opkg feed for $FEED_PRODUCT $FEED_VERSION ($FEED_ARCH)" \
			"# Install as /etc/opkg/onekvm-feed.conf on devices that already run this system version." \
			"# Shared packages live under packages/all and packages/$FEED_ARCH/{main,extensions};" \
			"# machine-specific packages live under targets/$FEED_PRODUCT." \
			"# Marketplace custom sources use /etc/opkg/onekvm-ext-{name}.conf (one source per file)." \
			"# Critical system components are updated only through signed sqfs system images." \
			"#"
		printf 'src onekvm-metadata %s/%s\n' "$base" "$SUBTREE_ALL"
		printf 'src onekvm-all %s/%s\n' "$base" "$SUBTREE_ALL"
		printf 'src onekvm-main %s/%s\n' "$base" "$SUBTREE_MAIN"
		printf 'src onekvm-extensions %s/%s\n' "$base" "$SUBTREE_EXT"
		printf 'src onekvm-target %s/%s\n' "$base" "$SUBTREE_TARGET"
	} >"$target_dir/feeds.conf.example"

	{
		printf '{\n'
		printf '  "format": "onekvm-feed-channel",\n'
		printf '  "version": 2,\n'
		printf '  "product": "%s",\n' "$FEED_PRODUCT"
		printf '  "arch": "%s",\n' "$FEED_ARCH"
		printf '  "system_version": "%s",\n' "$FEED_VERSION"
		printf '  "machine": "%s",\n' "$ONEKVM_MACHINE"
		printf '  "release_channel": "%s",\n' "$ONEKVM_RELEASE_CHANNEL"
		printf '  "base_url": "%s",\n' "$base"
		printf '  "feeds": {\n'
		printf '    "metadata": "%s",\n' "$SUBTREE_ALL"
		printf '    "all": "%s",\n' "$SUBTREE_ALL"
		printf '    "main": "%s",\n' "$SUBTREE_MAIN"
		printf '    "extensions": "%s",\n' "$SUBTREE_EXT"
		printf '    "target": "%s"\n' "$SUBTREE_TARGET"
		printf '  },\n'
		printf '  "system_update": "sqfs",\n'
		printf '  "notes": "Optional runtime and development IPKs separated by CPU architecture (packages/) and machine target (targets/). Critical system components require a signed sqfs system update."\n'
		printf '}\n'
	} >"$target_dir/channel.json"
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
	prev_view=$tmpdir/prev
	mkdir -p "$staged" "$prev_view"
	copied=0
	metadata=0

	for arch in all "$FEED_ARCH" "$FEED_MACHINE_ARCH"; do
		arch_dir=$IPK_DIR/$arch
		[ -d "$arch_dir" ] || continue
		for ipk in "$arch_dir"/*.ipk; do
			[ -f "$ipk" ] || continue
			name=$(basename "$ipk")
			is_feed_package "$name" || continue
			case "$arch" in
				all) dest_sub=$SUBTREE_ALL ;;
				"$FEED_MACHINE_ARCH") dest_sub=$SUBTREE_TARGET ;;
				*)
					if is_extension_package "$name"; then
						dest_sub=$SUBTREE_EXT
					else
						dest_sub=$SUBTREE_MAIN
					fi
					;;
			esac
			mkdir -p "$staged/$dest_sub"
			cp --reflink=auto --sparse=always "$ipk" "$staged/$dest_sub/$name"
			copied=$((copied + 1))
			case "$name" in
				onekvm-feed-metadata_*.ipk) metadata=$((metadata + 1)) ;;
			esac
		done
	done

	# Retain previously staged IPKs in this machine's 4 subtrees.
	for subtree in $MACHINE_SUBTREES; do
		previous=$FEED_ROOT/$subtree
		[ -d "$previous" ] || continue
		if [ -f "$previous/Packages" ]; then
			mkdir -p "$prev_view/$subtree"
			cp "$previous/Packages" "$prev_view/$subtree/Packages"
		fi
		for ipk in "$previous"/*.ipk; do
			[ -f "$ipk" ] || continue
			name=$(basename "$ipk")
			is_feed_package "$name" || continue
			mkdir -p "$staged/$subtree"
			if [ ! -f "$staged/$subtree/$name" ]; then
				cp --reflink=auto --sparse=always "$ipk" "$staged/$subtree/$name"
				copied=$((copied + 1))
			fi
			case "$name" in
				onekvm-feed-metadata_*.ipk) metadata=$((metadata + 1)) ;;
			esac
		done
	done

	[ "$copied" -gt 0 ] || {
		echo "no runtime packages found under $IPK_DIR" >&2
		exit 1
	}
	[ "$metadata" -gt 0 ] || {
		echo "missing onekvm-feed-metadata IPK under $IPK_DIR" >&2
		echo "build it with: make build package onekvm-feed-metadata" >&2
		exit 1
	}

	# Ensure every machine-owned subtree has a valid signed Packages index
	# (even if empty, e.g. before any arch extensions exist) so opkg update succeeds.
	for subtree in $MACHINE_SUBTREES; do
		mkdir -p "$staged/$subtree"
		if ls "$staged/$subtree"/*.ipk >/dev/null 2>&1; then
			index_directory "$staged/$subtree"
		else
			: >"$staged/$subtree/Packages"
		fi
	done

	finalize_indexes "$staged"
	write_channel_files "$staged"
	check_transition "$prev_view" "$staged"

	# Replace only this machine's 4 subtrees under FEED_ROOT, leaving other
	# architectures and targets intact.
	for subtree in $MACHINE_SUBTREES; do
		mkdir -p "$(dirname "$FEED_ROOT/$subtree")"
		rm -rf "$FEED_ROOT/$subtree"
		mv "$staged/$subtree" "$FEED_ROOT/$subtree"
	done
	rm -rf "$tmpdir"
	trap - EXIT

	printf 'staged feed: %s\n' "$FEED_ROOT"
	printf 'product=%s arch=%s version=%s packages=%s\n' \
		"$FEED_PRODUCT" "$FEED_ARCH" "$FEED_VERSION" "$copied"
	printf 'example feed config: %s/%s/feeds.conf.example\n' "$FEED_ROOT" "$SUBTREE_TARGET"
}

fetch_http_baseline() {
	base_url=$1
	target_dir=$2
	for subtree in $MACHINE_SUBTREES; do
		url=$base_url/$subtree/Packages
		out=$target_dir/$subtree/Packages
		mkdir -p "$target_dir/$subtree"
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
				rmdir -p "$target_dir/$subtree" 2>/dev/null || true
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
	# Build a view containing only this machine's 4 subtrees for transition checking.
	subset=$(mktemp -d "${TMPDIR:-/tmp}/onekvm-feed-subset.XXXXXX")
	baseline=$(mktemp -d "${TMPDIR:-/tmp}/onekvm-feed-baseline.XXXXXX")
	empty_dir=$(mktemp -d "${TMPDIR:-/tmp}/onekvm-feed-empty.XXXXXX")
	trap 'rm -rf "$subset" "$baseline" "$empty_dir"' EXIT

	for subtree in $MACHINE_SUBTREES; do
		if [ -f "$FEED_ROOT/$subtree/Packages" ]; then
			mkdir -p "$subset/$subtree"
			cp "$FEED_ROOT/$subtree/Packages" "$subset/$subtree/Packages"
		fi
	done

	case "$FEED_DEST" in
		*://*|*:*)
			case "$FEED_DEST" in
				*://*) remote_dest=${FEED_DEST%/}/$FEED_REL_PATH ;;
				*:) remote_dest=${FEED_DEST}$FEED_REL_PATH ;;
				*:/) remote_dest=${FEED_DEST}$FEED_REL_PATH ;;
				*) remote_dest=${FEED_DEST%/}/$FEED_REL_PATH ;;
			esac
			rsync_err=$baseline/.rsync.err
			write_only=0
			for subtree in $MACHINE_SUBTREES; do
				rsync -a --mkpath --chmod=Du=rwx,Dg=rx,Do=rx "$empty_dir/" "$remote_dest/$subtree/"
				if [ "$write_only" -eq 0 ]; then
					mkdir -p "$baseline/$subtree"
					if ! rsync -a --include='/Packages' --exclude='*' \
						"$remote_dest/$subtree/" "$baseline/$subtree/" 2>"$rsync_err"; then
						if grep -qi 'write-only server' "$rsync_err"; then
							write_only=1
						else
							cat "$rsync_err" >&2
							exit 1
						fi
					fi
				fi
			done
			rm -f "$rsync_err"
			if [ "$write_only" -eq 1 ]; then
				rm -rf "$baseline"
				mkdir -p "$baseline"
				fetch_http_baseline "${FEED_BASE_URL%/}/$FEED_REL_PATH" "$baseline"
			fi
			check_transition "$baseline" "$subset"
			for subtree in $MACHINE_SUBTREES; do
				rsync -a --delete --mkpath --chmod=Du=rwx,Dg=rx,Do=rx,Fu=rw,Fg=r,Fo=r \
					"$FEED_ROOT/$subtree/" "$remote_dest/$subtree/"
			done
			;;
		*)
			dest=$FEED_DEST/$FEED_REL_PATH
			for subtree in $MACHINE_SUBTREES; do
				if [ -f "$dest/$subtree/Packages" ]; then
					mkdir -p "$baseline/$subtree"
					cp "$dest/$subtree/Packages" "$baseline/$subtree/Packages"
				fi
			done
			check_transition "$baseline" "$subset"
			for subtree in $MACHINE_SUBTREES; do
				mkdir -p "$dest/$subtree"
				rsync -a --delete "$FEED_ROOT/$subtree/" "$dest/$subtree/"
			done
			;;
	esac
	rm -rf "$subset" "$baseline" "$empty_dir"
	trap - EXIT
	printf 'published feed: %s/%s (%s, %s)\n' "${FEED_DEST%/}" "$FEED_REL_PATH" "$FEED_ARCH" "$FEED_PRODUCT"
}

serve_feed() {
	if [ ! -d "$FEED_ROOT" ]; then
		stage_feed
	fi
	if [ -n "$FEED_CHANNEL_PREFIX" ]; then
		serve_root=$(CDPATH= cd -- "$FEED_ROOT/../.." && pwd)
	else
		serve_root=$(CDPATH= cd -- "$FEED_ROOT/.." && pwd)
	fi
	printf 'serving %s on http://0.0.0.0:%s/%s/\n' \
		"$serve_root" "$FEED_PORT" "$FEED_REL_PATH"
	cd "$serve_root"
	exec python3 -m http.server "$FEED_PORT" --bind 0.0.0.0
}

case "$ACTION" in
	stage) stage_feed ;;
	publish) publish_feed ;;
	serve) serve_feed ;;
esac
