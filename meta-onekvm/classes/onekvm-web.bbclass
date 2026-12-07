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
# pnpm for projects whose package.json names no packageManager; matches onekvm-ui.
ONEKVM_WEB_PNPM ?= "pnpm@10.8.0"
# Downloaded packages are shared between recipes and machines, like sccache.
ONEKVM_WEB_CACHE_DIR ?= "${@os.path.join(os.path.dirname(d.getVar('SSTATE_DIR')), 'web-cache')}"
do_compile[network] = "1"

onekvm_web_use_shared_cache() {
    export COREPACK_HOME=${ONEKVM_WEB_CACHE_DIR}/corepack
    export COREPACK_ENABLE_DOWNLOAD_PROMPT=0
    export npm_config_cache=${ONEKVM_WEB_CACHE_DIR}/npm
    export npm_config_store_dir=${ONEKVM_WEB_CACHE_DIR}/pnpm-store
}

onekvm_web_build() {
    # A subshell keeps the directory change and npm settings out of the task.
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
    onekvm_web_use_shared_cache
    export npm_config_audit=false npm_config_fund=false npm_config_update_notifier=false
    export CI=1
    mkdir -p "$HOME"
    cd "$web"
    if [ -f pnpm-lock.yaml ]; then
        pnpm=${ONEKVM_WEB_PNPM}
        if grep -q '"packageManager"' package.json; then
            pnpm=pnpm
        fi
        corepack $pnpm install --frozen-lockfile
        corepack $pnpm run ${ONEKVM_WEB_SCRIPT}
    elif [ -f package-lock.json ]; then
        npm ci
        npm run ${ONEKVM_WEB_SCRIPT}
    else
        bbfatal "no package-lock.json or pnpm-lock.yaml in ${S}"
    fi
    )
}
