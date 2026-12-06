# Opt-in packaging of one private, read-only runtime image inside an extension IPK.
ONEKVM_EXTENSION_RUNTIME_IMAGE = "1"
ONEKVM_EXTENSION_RUNTIME_IMAGE_ROOT = "${WORKDIR}/runtime-image-root"
ONEKVM_EXTENSION_RUNTIME_PREFIX = "/usr/lib/onekvm/extensions/${ONEKVM_EXTENSION_ID}"
ONEKVM_EXTENSION_RUNTIME_IMAGE_COMPRESSION ?= "gzip"
ONEKVM_EXTENSION_RUNTIME_IMAGE_COMPRESSION:sg2002 ?= "lz4"

DEPENDS += "squashfs-tools-native"
RDEPENDS:${PN} += "onekvm-extension-runtime-image"

do_install[cleandirs] += "${ONEKVM_EXTENSION_RUNTIME_IMAGE_ROOT}"
do_install[postfuncs] += "onekvm_extension_build_runtime_image"

python onekvm_extension_build_runtime_image() {
    import hashlib
    import json
    import os
    import re
    import stat
    import subprocess
    from pathlib import Path

    extension_id = d.getVar("ONEKVM_EXTENSION_ID")
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,62}", extension_id or ""):
        bb.fatal("invalid extension ID for runtime image: %r" % extension_id)
    root = Path(d.getVar("ONEKVM_EXTENSION_RUNTIME_IMAGE_ROOT"))
    prefix = Path("usr/lib/onekvm/extensions") / extension_id
    if not (root / prefix).is_dir():
        bb.fatal("stage the runtime image payload in /%s" % prefix)
    ancestors = set(prefix.parents)
    has_file = False
    components = {"bin", "lib", "share"}
    for directory, subdirs, files in os.walk(root):
        for name in subdirs + files:
            path = Path(directory) / name
            relative = path.relative_to(root)
            mode = path.lstat().st_mode
            readable_directory = stat.S_ISDIR(mode) and mode & 0o555 == 0o555
            if mode & 0o7022:
                bb.fatal("unsafe runtime image permissions: /%s" % relative)
            if relative == prefix or relative in ancestors:
                if readable_directory:
                    continue
            elif prefix in relative.parents:
                parts = relative.relative_to(prefix).parts
                if parts[0] not in components:
                    bb.fatal("runtime image entry must be in bin, lib or share: /%s" % relative)
                if readable_directory:
                    continue
                if len(parts) > 1 and stat.S_ISREG(mode) and path.stat().st_nlink == 1:
                    has_file = True
                    continue
            bb.fatal("unsafe runtime image entry: /%s" % relative)
    if not has_file:
        bb.fatal("runtime image payload is empty")

    architecture = {"aarch64": "arm64", "x86_64": "x86-64"}.get(
        d.getVar("TARGET_ARCH"), d.getVar("TARGET_ARCH"))
    release = root / "usr/lib/extension-release.d" / ("extension-release." + extension_id)
    release.parent.mkdir()
    release.write_text("ID=%s\nVERSION_ID=%s\nARCHITECTURE=%s\n" % (
        d.getVar("DISTRO"), d.getVar("DISTRO_VERSION"), architecture), encoding="utf-8")
    release.chmod(0o644)

    payload = Path(d.getVar("D")) / d.getVar("ONEKVM_EXTENSION_ROOT").lstrip("/")
    manifest_path = payload / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("api_version") != 2 or not manifest.get("architecture"):
        bb.fatal("runtime images require an API v2 manifest with an architecture")
    if "runtime_image" in manifest:
        bb.fatal("remove runtime_image from the source manifest; it is generated")
    runtime_path = "runtime/%s.raw" % extension_id
    image = payload / runtime_path
    image.parent.mkdir(exist_ok=True)
    if image.parent.is_symlink() or image.exists() or image.is_symlink():
        bb.fatal("runtime image path is reserved: %s" % runtime_path)
    compression = d.getVar("ONEKVM_EXTENSION_RUNTIME_IMAGE_COMPRESSION")
    if compression not in {"lz4", "gzip"}:
        bb.fatal("unsupported runtime image compression: %s" % compression)
    subprocess.run([
        "mksquashfs", str(root), str(image), "-comp", compression, "-noappend",
        "-all-root", "-no-xattrs", "-root-mode", "0755", "-processors", "1",
        "-no-progress",
    ], check=True)
    if image.stat().st_size > 240 * 1024 * 1024:
        bb.fatal("runtime image exceeds 240 MiB; leave room for the extension IPK")
    image.chmod(0o444)
    with image.open("rb") as raw:
        digest = hashlib.file_digest(raw, "sha256").hexdigest()
    manifest["runtime_image"] = {"path": runtime_path, "sha256": digest}
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
                             encoding="utf-8")
}
