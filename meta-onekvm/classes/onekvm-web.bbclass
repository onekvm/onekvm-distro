# Build a component's web bundle from its sources with the official Node.js
# release instead of committing the bundle.
#
# onekvm_web_build copies ${S} to ONEKVM_WEB_BUILD_DIR, installs the locked
# dependencies there and runs ONEKVM_WEB_SCRIPT; the bundle ends up under
# ONEKVM_WEB_BUILD_DIR. Building in a copy leaves an externalsrc tree
# untouched. Call it from do_compile, which externalsrc already reruns when
# the source tree changes.
ONEKVM_NODE_NATIVE ??= "nodejs-bin-native"
DEPENDS:append = " ${ONEKVM_NODE_NATIVE}"
ONEKVM_WEB_BUILD_DIR ?= "${WORKDIR}/web-build"
ONEKVM_WEB_SCRIPT ?= "build:web"
# Fallback for revisions predating the packageManager field.
ONEKVM_WEB_PNPM ?= "pnpm@10.8.0"
# Downloaded packages are shared between recipes and machines, like sccache.
ONEKVM_WEB_CACHE_DIR ?= "${@os.path.join(os.path.dirname(d.getVar('SSTATE_DIR')), 'web-cache')}"
do_compile[network] = "1"

onekvm_web_run() {
    export COREPACK_HOME=${ONEKVM_WEB_CACHE_DIR}/corepack
    export COREPACK_ENABLE_DOWNLOAD_PROMPT=0
    export CI=1
    mkdir -p "$HOME"

    pnpm=${ONEKVM_WEB_PNPM}
    if grep -q '"packageManager"' package.json; then
        pnpm=pnpm
    fi
    if [ ! -f pnpm-lock.yaml ]; then
        # The pinned terminal and OCR revisions still ship their old locks.
        # Import only in the build copy. Never install from an unlocked tree.
        [ -f package-lock.json ] || bbfatal "missing pnpm-lock.yaml in ${S}"
        corepack "$pnpm" import
    fi
    corepack "$pnpm" install --frozen-lockfile --store-dir="${ONEKVM_WEB_CACHE_DIR}/pnpm-store"
    corepack "$pnpm" run "$1"
}

onekvm_web_build() {
    # Keep the directory change and build environment local to this step.
    (
    web=${ONEKVM_WEB_BUILD_DIR}
    rm -rf "$web"
    mkdir -p "$web"
    # Copy what Git would commit: tracked files and untracked ones it does
    # not ignore, so node_modules, build trees and old bundles stay behind.
    if git -c safe.directory='*' -C ${S} rev-parse --is-inside-work-tree >/dev/null 2>&1; then
        git -c safe.directory='*' -C ${S} ls-files -z --cached --others --exclude-standard |
            tar -C ${S} --null --files-from=- --ignore-failed-read -cf - | tar -C "$web" -xf -
    else
        tar -C ${S} --exclude=.git --exclude=node_modules -cf - . | tar -C "$web" -xf -
    fi

    export HOME=${WORKDIR}/web-home
    cd "$web"
    onekvm_web_run "${ONEKVM_WEB_SCRIPT}"
    )
}
