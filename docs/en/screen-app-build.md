# Extension screen App builds

English | [简体中文](../zh/screen-app-build.md)

Tailscale, NetBird, ZeroTier, EasyTier and Wake on LAN own their screen App
sources in each repository's `screen-app/src/`. They keep the entry,
action configuration, business validation and status formatting as separate
TypeScript/TSX modules. Shared components, theme/font slots, RPC polling,
touch/rotary controls and common language packs are maintained once in
`onekvm-screen-display/packages/screen-ui` (`@onekvm/screen-ui`). Generated
bundles live in the ignored `screen-app/dist/` directory during local development.

Build extension IPKs through the normal Make entry points:

```sh
make ONEKVM_MACHINE=onekvm-nanokvm-pro build extension tailscale netbird zerotier easytier wake-on-lan
```

Recipes inherit `onekvm-screen-app`. Its `do_compile_screen_app` task runs
after configuration and before backend compilation, writing JS and PAK files
under the recipe's existing build directory. CMake and Make installation rules
receive that directory explicitly. IPKs install only the two runtime files in
the manifest's `screen-app` bundle directory; source modules stay in Git.
The framebuffer loader continues to load one compiled JS entry and its PAK
resources, including the App's localized font atlases.

`onekvm-screen-ui-native` supplies a fixed screen UI source SDK in the native
sysroot, independently of the framebuffer host. The shared Make include and
Bun helper stage the App and SDK in a temporary project under the existing
recipe build directory, then remove it after compilation. No source checkout
is modified and no device-side SDK dependency is introduced. Changing the SDK
revision rebuilds every consuming screen bundle.

`pocketjs-native` supplies the compiler, Bun and Noto Sans CJK fonts in the
recipe sysroot. Its `SRCREV` pins the `onekvm` branch of the OneKVM PocketJS
fork. When updating it, use the same commit for the PocketJS Rust dependencies
in the screen host's Cargo manifest and lockfile. The device recipe builds
its bundles, hint atlas and fallback font with these tools and fonts. Bun and
fonts have fixed versions and SHA-256 checksums. PocketJS dependencies use its
frozen Bun lock.
The native compiler recipe currently supports x86-64 build hosts. It is a
build dependency and is not installed on devices.

For working-tree packages, use `ONEKVM_DEBUG_WORKTREES` as described in
[debug-build.md](debug-build.md). Screen source changes participate in that
task's checksums. Local App-only builds are documented in each extension's
`screen-app/README.md`; no generated JS or PAK needs to be committed.
