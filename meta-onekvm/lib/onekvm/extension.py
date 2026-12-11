"""Packaging and validation for OneKVM runtime extensions."""


def onekvm_extension_console_errors(value, payload_root=None):
    from pathlib import Path, PurePosixPath
    if not isinstance(value, dict) or set(value) != {"entrypoint"}:
        return ["console must contain only entrypoint"]
    path = value["entrypoint"]
    if (not isinstance(path, str) or not path.startswith("web/") or not path.endswith(".js")
            or "\\" in path or "\0" in path or ".." in PurePosixPath(path).parts
            or str(PurePosixPath(path)) != path):
        return ["console.entrypoint must be safe JavaScript under web/"]
    if payload_root is not None:
        root = Path(payload_root)
        if not (root / path).is_file() or any(
                (root / Path(*PurePosixPath(path).parts[:n])).is_symlink()
                for n in range(1, len(PurePosixPath(path).parts) + 1)):
            return ["console.entrypoint must be a packaged regular file without symlinks"]
    return []


def onekvm_extension_browser_only(manifest):
    """Only static UI contributions may omit device process limits and checks."""
    schema = manifest.get("settings_schema")
    properties = schema.get("properties") if isinstance(schema, dict) else None
    service = properties.get("service_enabled") if isinstance(properties, dict) else None
    return (
        manifest.get("kind") == "service"
        and isinstance(service, dict)
        and service.get("type") == "boolean"
        and service.get("default") is False
        and service.get("readOnly") is True
        and any(manifest.get(field) for field in ("page", "toolbar", "toolbox", "shell", "console"))
        and not any(manifest.get(field) for field in (
            "permissions", "capabilities", "kernel_modules", "controller", "methods",
            "services", "lifecycle", "routes", "socket_activation", "settings_reload", "settings_output",
            "auth_provider", "video", "directories",
        ))
    )


def onekvm_extension_data_only(manifest):
    """A static contribution package has no device process to validate."""
    contributions = manifest.get("contributions")
    return (
        manifest.get("kind") == "service"
        and isinstance(contributions, list)
        and bool(contributions)
        and all(isinstance(item, dict) and not item.get("method") for item in contributions)
        and not any(manifest.get(field) for field in (
            "entrypoint", "permissions", "capabilities", "kernel_modules", "controller",
            "methods", "services", "lifecycle", "routes", "socket_activation", "settings_reload",
            "settings_output", "auth_provider", "video", "directories", "runtime_identity",
            "runtime_image", "healthcheck", "page", "toolbar", "shell", "console", "toolbox",
        ))
    )


def onekvm_extension_toolbox_errors(value, payload_root=None):
    import re
    from pathlib import Path, PurePosixPath
    errors = []
    def error(message):
        errors.append("toolbox: " + message)
    def title(text):
        return isinstance(text, str) and bool(text.strip()) and len(text) <= 120 and not any(ord(c) < 32 or 127 <= ord(c) <= 159 for c in text)
    def subtitle(text):
        return isinstance(text, str) and bool(text.strip()) and len(text) <= 160 and not any(ord(c) < 32 or 127 <= ord(c) <= 159 for c in text)
    def resource(path, suffixes):
        safe = (isinstance(path, str) and path.startswith("web/") and "\\" not in path
                and "\0" not in path and ".." not in PurePosixPath(path).parts
                and str(PurePosixPath(path)) == path and Path(path).suffix.lower() in suffixes and (suffixes != {".js"} or path.endswith(".js")))
        if not safe:
            error("invalid resource path")
        elif payload_root is not None:
            file = Path(payload_root) / path
            # Every path component must resolve without symlinks.
            if not file.is_file() or any((Path(payload_root) / Path(*PurePosixPath(path).parts[:n])).is_symlink() for n in range(1, len(PurePosixPath(path).parts) + 1)):
                error("resource must be a packaged regular file: " + path)
    if value is None:
        return errors
    if not isinstance(value, dict) or set(value) != {"items"} or not isinstance(value.get("items"), list) or len(value["items"]) > 16:
        error("expected items array with at most 16 entries")
        return errors
    seen = set()
    for item in value["items"]:
        required = {"id", "title", "presentation", "view"}
        if not isinstance(item, dict) or not required.issubset(item) or set(item) - (required | {"subtitle", "i18n", "icon", "order", "layout", "size"}):
            error("invalid item fields")
            continue
        id = item["id"]
        if not isinstance(id, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,62}", id) or id in seen:
            error("invalid or duplicate item id")
        else:
            seen.add(id)
        if not title(item["title"]):
            error("title must contain 1 to 120 characters without controls")
        has_subtitle = "subtitle" in item
        if has_subtitle and not subtitle(item["subtitle"]):
            error("subtitle must contain 1 to 160 characters without controls")
        translations = item.get("i18n", {})
        if not isinstance(translations, dict) or len(translations) > 32:
            error("invalid translations")
        else:
            for locale, translation in translations.items():
                expected = {"title", "subtitle"} if has_subtitle else {"title"}
                if not isinstance(locale, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,35}", locale) or not isinstance(translation, dict) or set(translation) != expected or not title(translation["title"]) or (has_subtitle and not subtitle(translation["subtitle"])):
                    error("invalid translated title or subtitle")
        order = item.get("order", 0)
        if type(order) is not int or not -2147483648 <= order <= 2147483647:
            error("order must be a signed 32 bit integer")
        if item["presentation"] not in ("drawer", "window"):
            error("presentation must be drawer or window")
        if item.get("layout", "padded") not in ("padded", "edge-to-edge"):
            error("layout must be padded or edge-to-edge")
        if item.get("size") is not None:
            size = item["size"]
            if not isinstance(size, dict) or set(size) - {"width", "height"} or any(n is not None and (type(n) is not int or not 1 <= n <= 4096) for n in size.values()):
                error("size dimensions must be integers from 1 to 4096")
        view = item["view"]
        if not isinstance(view, dict) or set(view) != {"renderer", "entrypoint"} or view["renderer"] not in ("vue", "web-component"):
            error("view must contain renderer vue or web-component and entrypoint")
        else:
            resource(view["entrypoint"], {".js"})
        if item.get("icon") is not None:
            icon = item["icon"]
            if not isinstance(icon, dict):
                error("invalid icon")
            elif icon.get("source") == "lucide":
                if set(icon) != {"source", "name"} or not isinstance(icon.get("name"), str) or not re.fullmatch(r"[a-z][a-z0-9-]{0,62}", icon["name"]):
                    error("invalid Lucide icon")
            elif icon.get("source") == "custom" and set(icon) == {"source", "path"}:
                resource(icon["path"], {".svg", ".png", ".webp"})
            else:
                error("invalid icon fields")
    return errors

def onekvm_extension_page_registration_errors(extension_id, source):
    import re

    # Statically declared page registrations must match the manifest. Dynamic
    # registrations remain subject to the browser runtime's strict ID check.
    registrations = re.findall(
        r"\bruntime\s*\.\s*register\s*\(\s*(['\"])([a-z0-9-]+)\1\s*,", source)
    return ["Vue page registers %r instead of manifest ID %r" % (registered, extension_id)
            for _quote, registered in registrations if registered != extension_id]


def onekvm_extension_icon_limits():
    """Largest custom package icon: bytes, and pixels per side for PNG or WebP.

    Package icons show at most about 28 px wide.
    """
    return 16 * 1024, 128

def onekvm_extension_icon_size(content):
    """Pixel size from a PNG or WebP header, or None."""
    import struct

    if content[:8] == b"\x89PNG\r\n\x1a\n" and content[12:16] == b"IHDR" and len(content) >= 24:
        return struct.unpack(">II", content[16:24])
    if content[:4] != b"RIFF" or content[8:12] != b"WEBP":
        return None
    chunk = content[12:16]
    if chunk == b"VP8 " and len(content) >= 30:
        return (int.from_bytes(content[26:28], "little") & 0x3fff,
                int.from_bytes(content[28:30], "little") & 0x3fff)
    if chunk == b"VP8L" and len(content) >= 25:
        bits = int.from_bytes(content[21:25], "little")
        return ((bits & 0x3fff) + 1, ((bits >> 14) & 0x3fff) + 1)
    if chunk == b"VP8X" and len(content) >= 30:
        return (int.from_bytes(content[24:27], "little") + 1,
                int.from_bytes(content[27:30], "little") + 1)
    return None

def onekvm_extension_icon_problem(path):
    """Why a custom package icon breaks the size limits, or an empty string."""
    import os

    max_bytes, max_pixels = onekvm_extension_icon_limits()
    try:
        with open(path, "rb") as source:
            content = source.read(max_bytes + 1)
    except OSError as error:
        return "cannot be read: %s" % error
    if not content:
        return "is empty"
    if len(content) > max_bytes:
        return "is larger than %d KiB" % (max_bytes // 1024)
    if os.path.splitext(path)[1].lower() in (".png", ".webp"):
        size = onekvm_extension_icon_size(content)
        if size is None:
            return "is not a readable PNG or WebP image"
        if not all(1 <= side <= max_pixels for side in size):
            return "is %dx%d px; use at most %dx%d px" % (size[0], size[1], max_pixels, max_pixels)
    return ""

def onekvm_extension_icon_data_url(payload_root, manifest):
    import base64
    import os

    icon = manifest.get("icon")
    if not isinstance(icon, dict):
        page = manifest.get("page")
        if isinstance(page, dict):
            icon = page.get("icon")
    if not isinstance(icon, dict) or icon.get("source") != "custom":
        return ""
    icon_path = icon.get("path")
    if not isinstance(icon_path, str):
        return ""
    absolute = os.path.join(payload_root, icon_path)
    try:
        size = os.path.getsize(absolute)
    except OSError:
        return ""
    if size < 1 or size > onekvm_extension_icon_limits()[0]:
        return ""
    extension = os.path.splitext(icon_path)[1].lower()
    mime = {
        ".svg": "image/svg+xml",
        ".png": "image/png",
        ".webp": "image/webp",
    }.get(extension)
    if not mime:
        return ""
    try:
        with open(absolute, "rb") as source:
            content = source.read()
    except OSError:
        return ""
    return "data:%s;base64,%s" % (mime, base64.b64encode(content).decode("ascii"))

def onekvm_extension_manifest_metadata(d, manifest_path):
    import base64
    import json
    import os

    import bb

    try:
        with open(manifest_path, "r", encoding="utf-8") as source:
            manifest = json.load(source)
    except OSError as error:
        bb.fatal("%s: cannot read packaged extension manifest: %s" %
                 (d.getVar("PN"), error))
    except ValueError as error:
        bb.fatal("%s: cannot publish invalid extension manifest: %s" %
                 (d.getVar("PN"), error))
    canonical = json.dumps(manifest, separators=(",", ":"), sort_keys=True)
    encoded = base64.b64encode(canonical.encode("utf-8")).decode("ascii")
    lines = [
        "X-OneKVM-Extension-Version: %s" % manifest["version"],
        "X-OneKVM-Extension-Manifest: %s" % encoded,
    ]
    payload_root = os.path.dirname(manifest_path)
    installed_size = 0
    for walk_root, _directories, files in os.walk(payload_root, followlinks=False):
        for name in files:
            path = os.path.join(walk_root, name)
            if os.path.isfile(path) and not os.path.islink(path):
                try:
                    installed_size += os.path.getsize(path)
                except OSError:
                    pass
    if installed_size:
        lines.append("Installed-Size: %s" % installed_size)
    icon = onekvm_extension_icon_data_url(payload_root, manifest)
    if icon:
        lines.append("X-OneKVM-Extension-Icon: %s" % icon)
    return "\n".join(lines)


def prepare_ipk_metadata(d):
    import json
    import os

    import bb
    import oe.packagedata

    pn = d.getVar("PN")
    pkgdata = oe.packagedata.read_subpkgdata(pn, d)
    package = d.createCopy()
    package.setVar("PKG", pn)
    package.setVar("RDEPENDS", pkgdata.get("RDEPENDS:" + pn, ""))
    oe.packagedata.mapping_rename_hook(package)
    names = bb.utils.explode_dep_versions2(package.getVar("RDEPENDS") or "")
    for script in ("pkg_preinst", "pkg_postinst", "pkg_prerm", "pkg_postrm"):
        if pkgdata.get("%s:%s" % (script, pn), "").strip():
            bb.fatal("%s: extension packages may not define %s" % (pn, script))
    manifest_path = os.path.join(
        d.getVar("PKGDEST"), pn,
        d.getVar("ONEKVM_EXTENSION_ROOT").lstrip("/"),
        "manifest.json")
    with open(manifest_path, encoding="utf-8") as source:
        manifest = json.load(source)
    runtime = manifest.get("privileged_runtime")
    if ("onekvm-samba-runtime" in names) != (runtime is not None):
        bb.fatal("%s: declare the privileged runtime in both manifest.json and RDEPENDS" % pn)
    for name in unsupported_dependencies(names, runtime, pn):
        bb.fatal("%s: unsupported dependency %r; bundle non-platform shared libraries under the extension root" %
                 (pn, name))
    metadata = onekvm_extension_manifest_metadata(d, manifest_path)
    d.setVar("PACKAGE_ADD_METADATA_IPK:%s" % pn, metadata)


COMPONENT_DEPENDENCIES = frozenset({
    ("onekvm-extension-codex", "openai-codex"),
    ("onekvm-extension-firewall", "nftables"),
    ("onekvm-extension-nanokvm-oled", "onekvm-extension-nanokvm-oled-dbus"),
    ("onekvm-extension-pangolin", "pangolin-newt"),
    ("onekvm-extension-rdp", "onekvm-freerdp"),
    ("onekvm-extension-tailscale", "onekvm-tailscale-state-write"),
    ("onekvm-extension-zerotier", "onekvm-zerotier-state-write"),
})


# Keep these lists in sync with the extension host and DevKit.
PLATFORM_DEPENDENCIES = frozenset("""
cloudflared ddns-go easytier frpc kmod libcrypto3 libcurl4
libgcc1 libjpeg62 libjson-c5 libsqlite3-0 libssl3 libstdc++6
libsystemd0 musl netbird newt npc onekvm-core onekvm-ddns-go-storage-transaction
onekvm-extension-dedicated-account onekvm-extension-dedicated-ipc
onekvm-extension-graceful-stop onekvm-extension-host onekvm-extension-npu-runtime
onekvm-extension-runtime-image onekvm-extension-storage-continuous-write
onekvm-extension-storage-runtime-write onekvm-extension-storage-transaction-write
onekvm-plugin-manager onekvm-ui rathole tailscale vnt
wireguard-tools zerotier-one
""".split())


def unsupported_dependencies(names, runtime=None, package=None):
    return [name for name in names if name not in PLATFORM_DEPENDENCIES
            and (package, name) not in COMPONENT_DEPENDENCIES
            and not (package == "onekvm-extension-samba" and name == runtime == "onekvm-samba-runtime")
            and not name.startswith("onekvm-kernel-module-")]


def storage_dependency(d):
    import json
    import os

    pn = d.getVar("PN")
    path = os.path.join(d.getVar("PKGDEST"), pn,
                        d.getVar("ONEKVM_EXTENSION_ROOT").lstrip("/"), "manifest.json")
    with open(path, encoding="utf-8") as source:
        manifest = json.load(source)
    for permission in {"storage-continuous-write", "storage-transaction-write"}:
        if permission in manifest.get("permissions", []):
            d.appendVar("RDEPENDS:" + pn, " onekvm-extension-" + permission)
    if "stop_timeout_seconds" in manifest:
        d.appendVar("RDEPENDS:" + pn, " onekvm-extension-graceful-stop")


def qa(d):
    import json
    import os
    import re
    import stat
    import urllib.parse

    import bb

    pn = d.getVar("PN")
    extension_id = d.getVar("ONEKVM_EXTENSION_ID")
    version = d.getVar("ONEKVM_EXTENSION_VERSION")
    api_version = int(d.getVar("ONEKVM_EXTENSION_API_VERSION"))
    target_arch = d.getVar("TARGET_ARCH")

    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,62}", extension_id or ""):
        bb.fatal("%s: invalid ONEKVM_EXTENSION_ID %r" % (pn, extension_id))
    if pn != "onekvm-extension-" + extension_id:
        bb.fatal("%s: package name must be onekvm-extension-%s" % (pn, extension_id))
    if not re.fullmatch(r"[0-9A-Za-z][0-9A-Za-z._+-]{0,63}", version or ""):
        bb.fatal("%s: unsafe extension version %r" % (pn, version))

    for script_name in ("pkg_preinst", "pkg_postinst", "pkg_prerm", "pkg_postrm"):
        script = d.getVar("%s:%s" % (script_name, pn)) or ""
        if script.strip():
            bb.fatal("%s: extension packages may not define %s" % (pn, script_name))

    package_root = os.path.join(d.getVar("PKGDEST"), pn)
    relative_root = os.path.join(
        "data", "onekvm", "apps", extension_id, version)
    payload_root = os.path.join(package_root, relative_root)
    if not os.path.isdir(payload_root):
        bb.fatal("%s: missing payload directory /%s" % (pn, relative_root))

    payload_files = []
    for walk_root, directories, files in os.walk(package_root, followlinks=False):
        for name in directories + files:
            path = os.path.join(walk_root, name)
            rel = os.path.relpath(path, package_root)
            # opkg writes CONTROL next to the payload after do_package.
            if rel == "CONTROL" or rel.startswith("CONTROL" + os.sep) or rel == "DEBIAN" or rel.startswith("DEBIAN" + os.sep):
                continue
            if (relative_root.startswith(rel + os.sep)
                    and os.path.isdir(path) and not os.path.islink(path)):
                continue
            if rel != relative_root and not rel.startswith(relative_root + os.sep):
                bb.fatal("%s: payload escapes /%s: /%s" %
                         (pn, relative_root, rel))
            if os.path.islink(path):
                target = os.readlink(path)
                if os.path.isabs(target):
                    bb.fatal("%s: absolute symlink is forbidden: /%s -> %s" %
                             (pn, rel, target))
                resolved = os.path.normpath(os.path.join(os.path.dirname(rel), target))
                if resolved != relative_root and not resolved.startswith(relative_root + os.sep):
                    bb.fatal("%s: symlink escapes extension root: /%s -> %s" %
                             (pn, rel, target))
            if os.path.isfile(path) and not os.path.islink(path):
                payload_files.append(path)

    manifest_path = os.path.join(payload_root, "manifest.json")
    try:
        with open(manifest_path, "r", encoding="utf-8") as manifest_file:
            manifest = json.load(manifest_file)
    except (OSError, ValueError) as error:
        bb.fatal("%s: invalid manifest.json: %s" % (pn, error))

    expected = {
        "id": extension_id,
        "version": version,
        "api_version": api_version,
        "architecture": target_arch,
    }
    for key, wanted in expected.items():
        if manifest.get(key) != wanted:
            bb.fatal("%s: manifest %s=%r, expected %r" %
                     (pn, key, manifest.get(key), wanted))

    if "runtime_image" in manifest and d.getVar("ONEKVM_EXTENSION_RUNTIME_IMAGE") != "1":
        bb.fatal("%s: runtime_image is generated by onekvm-extension-runtime-image" % pn)

    services = manifest.get("services", [])
    methods = manifest.get("methods", [])
    command_methods = methods.values() if isinstance(methods, dict) else (
        methods if isinstance(methods, list) else [])
    has_commands = any(isinstance(method, dict) and method.get("command") for method in command_methods)
    if manifest.get("privileged_runtime") is not None and (
            extension_id != "samba" or manifest["privileged_runtime"] != "onekvm-samba-runtime"
            or manifest.get("runtime_identity") != "dedicated" or not has_commands
            or not isinstance(services, list)
            or not any(isinstance(service, dict) and service.get("unit") == "onekvm-samba-manager.service"
                       for service in services)):
        bb.fatal("%s: unsupported privileged runtime declaration" % pn)

    if "runtime_identity" in manifest:
        external_units = any(isinstance(service, dict) and service.get("unit") for service in services)
        command_frontend = not manifest.get("entrypoint") and not manifest.get("controller") and has_commands
        if (manifest["runtime_identity"] != "dedicated" or api_version != 2
                or manifest.get("kind") == "environment"
                or any(permission in ("host-root", "host-unrestricted", "container-admin")
                       for permission in manifest.get("permissions", []))
                or (external_units and not command_frontend)):
            bb.fatal("%s: runtime_identity requires an unprivileged API v2 entrypoint, controller or command helper" % pn)
        dependencies = bb.utils.explode_dep_versions2(d.getVar("RDEPENDS:" + pn) or "")
        if dependencies.get("onekvm-extension-dedicated-account") != []:
            bb.fatal("%s: dedicated runtime account requires the onekvm-extension-dedicated-account dependency" % pn)
        unix_routes = any(isinstance(route, dict) and route.get("backend") == "unix"
                          for route in manifest.get("routes", []))
        if (external_units or unix_routes) and dependencies.get("onekvm-extension-dedicated-ipc") != []:
            bb.fatal("%s: dedicated runtime IPC requires the onekvm-extension-dedicated-ipc dependency" % pn)

    def validate_icon(icon, label):
        if icon is None:
            return
        if not isinstance(icon, dict) or "source" not in icon:
            bb.fatal("%s: extension %s icon is invalid" % (pn, label))
        if icon["source"] == "lucide":
            if (set(icon) != {"source", "name"}
                    or not isinstance(icon["name"], str)
                    or not re.fullmatch(r"[a-z][a-z0-9-]{0,62}", icon["name"])):
                bb.fatal("%s: lucide %s icon requires a kebab-case name" % (pn, label))
        elif icon["source"] == "custom":
            icon_path = icon.get("path")
            if (set(icon) != {"source", "path"}
                    or not isinstance(icon_path, str)
                    or not icon_path.startswith("web/")
                    or os.path.isabs(icon_path)
                    or os.path.normpath(icon_path) != icon_path
                    or os.path.splitext(icon_path)[1].lower() not in {".svg", ".png", ".webp"}
                    or not os.path.isfile(os.path.join(payload_root, icon_path))):
                bb.fatal("%s: custom %s icon is invalid or not packaged" % (pn, label))
            problem = onekvm_extension_icon_problem(os.path.join(payload_root, icon_path))
            if problem:
                bb.fatal("%s: custom %s icon %s %s" % (pn, label, icon_path, problem))
        else:
            bb.fatal("%s: unsupported extension %s icon source" % (pn, label))

    if api_version == 2:
        allowed_keys = {
            "manifest_version", "id", "name", "version", "api_version", "architecture", "kind", "author", "homepage",
            "entrypoint", "kernel_modules", "permissions", "capabilities", "settings_schema",
            "secret_fields", "memory_budget", "resource_limits", "healthcheck", "page", "toolbar", "shell", "console", "toolbox", "lifecycle",
            "settings_reload", "settings_output", "i18n", "icon", "device_variants", "device_compatibility",
            "default_enabled", "activation_conflicts", "services", "controller", "methods", "stop_timeout_seconds",
            "routes", "video", "directories", "auth_provider", "socket_activation",
            "extension_points", "contributions", "runtime_image", "runtime_identity", "privileged_runtime",
        }
        unknown = set(manifest) - allowed_keys
        if unknown:
            bb.fatal("%s: manifest has unknown v2 fields: %s" %
                     (pn, ", ".join(sorted(unknown))))
        manifest_version = manifest.get("manifest_version", 0)
        if (not isinstance(manifest_version, int)
                or isinstance(manifest_version, bool)
                or manifest_version not in {0, 1, 2}):
            bb.fatal("%s: unsupported manifest_version %r" %
                     (pn, manifest_version))
        memory_budget = manifest.get("memory_budget")
        if (memory_budget is not None
                and (not isinstance(memory_budget, str)
                     or not re.fullmatch(r"[1-9][0-9]*[KMG]", memory_budget))):
            bb.fatal("%s: memory_budget must be a positive K/M/G size" % pn)
        author = manifest.get("author")
        if (author is not None
                and (not isinstance(author, str) or not author
                     or author.strip() != author or len(author) > 120)):
            bb.fatal("%s: author must contain 1 to 120 trimmed characters" % pn)
        homepage = manifest.get("homepage")
        if homepage is not None:
            parsed_homepage = urllib.parse.urlparse(homepage) if isinstance(homepage, str) else None
            if (parsed_homepage is None or parsed_homepage.scheme not in {"http", "https"}
                    or not parsed_homepage.netloc or parsed_homepage.username is not None
                    or parsed_homepage.password is not None):
                bb.fatal("%s: homepage must be an HTTP(S) URL without credentials" % pn)
        translations = manifest.get("i18n")
        if (not isinstance(translations, dict) or "default" not in translations
                or not translations):
            bb.fatal("%s: manifest i18n.default is required" % pn)
        for locale, translation in translations.items():
            if (locale != "default"
                    and not re.fullmatch(r"[a-z]{2,3}(?:[-_][A-Za-z0-9]{2,8})*", locale)):
                bb.fatal("%s: invalid manifest locale %r" % (pn, locale))
            if not isinstance(translation, dict) or set(translation) != {"name", "description"}:
                bb.fatal("%s: locale %s requires name and description" % (pn, locale))
            name = translation["name"]
            description = translation["description"]
            if not isinstance(name, str) or not name.strip() or len(name) > 80:
                bb.fatal("%s: locale %s name must contain 1 to 80 characters" % (pn, locale))
            if (not isinstance(description, str) or not description.strip()
                    or len(description) > 280):
                bb.fatal("%s: locale %s description must contain 1 to 280 characters" % (pn, locale))
        services = manifest.get("services", [])
        if not isinstance(services, list):
            bb.fatal("%s: services must be an array" % pn)
        service_ids = set()
        for service in services:
            if (not isinstance(service, dict)
                    or set(service) - {"id", "i18n", "unit"}
                    or not {"id", "i18n"}.issubset(service)):
                bb.fatal("%s: service must contain id, i18n, and optional unit" % pn)
            service_id = service["id"]
            if (not isinstance(service_id, str)
                    or not re.fullmatch(r"[a-z][a-z0-9_]{0,62}", service_id)
                    or service_id in service_ids):
                bb.fatal("%s: service id is invalid or duplicate: %r" %
                         (pn, service_id))
            service_ids.add(service_id)
            service_unit = service.get("unit")
            if service_unit is not None:
                unit_prefixes = (
                    "onekvm-%s" % extension_id,
                    "onekvm-extension-%s" % extension_id,
                )
                unit_name = (service_unit[:-len(".service")]
                             if isinstance(service_unit, str)
                             and service_unit.endswith(".service") else "")
                if (not unit_name
                        or not any(unit_name == prefix or unit_name.startswith(prefix + "-")
                                   for prefix in unit_prefixes)):
                    bb.fatal("%s: service %s unit is outside the extension namespace" %
                             (pn, service_id))
            service_translations = service["i18n"]
            if (not isinstance(service_translations, dict)
                    or "default" not in service_translations
                    or not service_translations):
                bb.fatal("%s: service %s i18n.default is required" %
                         (pn, service_id))
            for locale, translation in service_translations.items():
                if (locale != "default"
                        and not re.fullmatch(r"[a-z]{2,3}(?:[-_][A-Za-z0-9]{2,8})*", locale)):
                    bb.fatal("%s: invalid service %s locale %r" %
                             (pn, service_id, locale))
                if (not isinstance(translation, dict)
                        or set(translation) != {"name", "description"}):
                    bb.fatal("%s: service %s locale %s requires name and description" %
                             (pn, service_id, locale))
                name = translation["name"]
                description = translation["description"]
                if not isinstance(name, str) or not name.strip() or len(name) > 80:
                    bb.fatal("%s: service %s locale %s name must contain 1 to 80 characters" %
                             (pn, service_id, locale))
                if (not isinstance(description, str) or not description.strip()
                        or len(description) > 280):
                    bb.fatal("%s: service %s locale %s description must contain 1 to 280 characters" %
                             (pn, service_id, locale))
        variants = manifest.get("device_variants", [])
        if (not isinstance(variants, list)
                or any(not isinstance(variant, str)
                       or not re.fullmatch(r"[a-z0-9][a-z0-9._-]{0,62}", variant)
                       for variant in variants)
                or len(variants) != len(set(variants))):
            bb.fatal("%s: device_variants must be a unique variant name array" % pn)
        compatibility = manifest.get("device_compatibility", [])
        if variants and compatibility:
            bb.fatal("%s: device_variants and device_compatibility are mutually exclusive" % pn)
        if not isinstance(compatibility, list):
            bb.fatal("%s: device_compatibility must be an array" % pn)
        compatible_machines = set()
        for item in compatibility:
            if (not isinstance(item, dict)
                    or set(item) - {"machine", "variants"}
                    or "machine" not in item):
                bb.fatal("%s: device_compatibility entry has invalid fields" % pn)
            machine = item["machine"]
            compatible_variants = item.get("variants", [])
            if (not isinstance(machine, str)
                    or not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,62}", machine)
                    or machine in compatible_machines):
                bb.fatal("%s: compatible machine is invalid or duplicate" % pn)
            if (not isinstance(compatible_variants, list)
                    or any(not isinstance(variant, str)
                           or not re.fullmatch(r"[a-z0-9][a-z0-9._-]{0,62}", variant)
                           for variant in compatible_variants)
                    or len(compatible_variants) != len(set(compatible_variants))):
                bb.fatal("%s: compatible variants are invalid or duplicate for %s" %
                         (pn, machine))
            compatible_machines.add(machine)
        if not isinstance(manifest.get("default_enabled", False), bool):
            bb.fatal("%s: default_enabled must be a boolean" % pn)
        activation_conflicts = manifest.get("activation_conflicts", [])
        conflict_extensions = set()
        if not isinstance(activation_conflicts, list):
            bb.fatal("%s: activation_conflicts must be an array" % pn)
        for conflict in activation_conflicts:
            if (not isinstance(conflict, dict)
                    or set(conflict) - {"extension", "machines"}
                    or not {"extension"}.issubset(conflict)):
                bb.fatal("%s: activation conflict has invalid fields" % pn)
            extension = conflict["extension"]
            machines = conflict.get("machines", [])
            if (not isinstance(extension, str)
                    or not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,62}", extension)
                    or extension == manifest["id"]
                    or extension in conflict_extensions):
                bb.fatal("%s: activation conflict extension is invalid or duplicate" % pn)
            if (not isinstance(machines, list)
                    or any(not isinstance(machine, str)
                           or not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,62}", machine)
                           for machine in machines)
                    or len(machines) != len(set(machines))):
                bb.fatal("%s: activation conflict machines are invalid or duplicate" % pn)
            conflict_extensions.add(extension)
        routes = manifest.get("routes", [])
        if not isinstance(routes, list) or len(routes) > 16:
            bb.fatal("%s: routes must be an array with at most 16 entries" % pn)
        route_pattern = re.compile(
            r"[a-z0-9][a-z0-9._-]{0,62}(?:/[a-z0-9][a-z0-9._-]{0,62})*")
        route_paths = []
        for route in routes:
            if (not isinstance(route, dict)
                    or set(route) - {"path", "backend", "socket", "port", "auth"}
                    or not {"path", "backend", "auth"}.issubset(route)):
                bb.fatal("%s: extension route has invalid fields" % pn)
            route_path = route["path"]
            if (not isinstance(route_path, str) or len(route_path) > 128
                    or (route_path and not route_pattern.fullmatch(route_path))):
                bb.fatal("%s: invalid extension route path %r" % (pn, route_path))
            if any(route_path == existing
                    or not route_path or not existing
                    or route_path.startswith(existing + "/")
                    or existing.startswith(route_path + "/")
                    for existing in route_paths):
                bb.fatal("%s: duplicate or overlapping extension route path %r" %
                         (pn, route_path))
            route_paths.append(route_path)
            if route["auth"] not in {"session", "passthrough", "public"}:
                bb.fatal("%s: extension route %s has unsupported auth mode" %
                         (pn, route_path))
            if route["backend"] == "file":
                if "socket" in route or "port" in route:
                    bb.fatal("%s: file route %s does not accept a socket or port" %
                             (pn, route_path))
            elif route["backend"] == "unix":
                socket_name = route.get("socket")
                if (not isinstance(socket_name, str) or not socket_name
                        or "/" in socket_name or "\0" in socket_name
                        or os.path.isabs(socket_name)
                        or os.path.normpath(socket_name) != socket_name
                        or "port" in route):
                    bb.fatal("%s: Unix route %s requires only a socket filename" %
                             (pn, route_path))
            elif route["backend"] == "http":
                port = route.get("port")
                if (not isinstance(port, int) or isinstance(port, bool)
                        or port < 1024 or port > 65535
                        or "socket" in route):
                    bb.fatal("%s: HTTP route %s requires a loopback port" %
                             (pn, route_path))
                if "network" not in manifest.get("permissions", []):
                    bb.fatal("%s: HTTP route %s requires network permission" %
                             (pn, route_path))
            else:
                bb.fatal("%s: extension route %s has unsupported backend" %
                         (pn, route_path))
        validate_icon(manifest.get("icon"), "top-level")
        kind = manifest.get("kind")
        if kind not in {"protocol", "service", "network", "cloud-provider", "environment"}:
            bb.fatal("%s: unsupported extension kind %r" % (pn, kind))
        if kind == "environment" and any(manifest.get(field) for field in (
                "entrypoint", "controller", "socket_activation", "services", "default_enabled")):
            bb.fatal("%s: environment packages cannot declare a resident service or default_enabled" % pn)
        kernel_modules = manifest.get("kernel_modules", [])
        if (not isinstance(kernel_modules, list) or len(kernel_modules) > 16
                or any(not isinstance(module, str)
                       or not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,62}", module)
                       for module in kernel_modules)
                or len(set(kernel_modules)) != len(kernel_modules)):
            bb.fatal("%s: kernel_modules must contain at most 16 unique module names" % pn)
        if kind == "protocol" and kernel_modules:
            bb.fatal("%s: protocol extensions may not require kernel modules" % pn)
        if manifest.get("settings_reload", "") not in {"", "watch"}:
            bb.fatal("%s: unsupported settings_reload" % pn)
        activation = manifest.get("socket_activation")
        if activation is not None:
            if (not isinstance(activation, dict)
                    or set(activation) != {"address_setting", "port_setting"}
                    or not manifest.get("entrypoint") or manifest.get("controller")
                    or manifest.get("settings_reload") == "watch"
                    or "network" not in manifest.get("permissions", [])):
                bb.fatal("%s: socket_activation requires a network entrypoint and restart-based settings" % pn)
            properties = manifest.get("settings_schema", {}).get("properties", {})
            for field, kind in (("address_setting", "string"), ("port_setting", "integer")):
                setting = activation[field]
                if (not isinstance(setting, str)
                        or not re.fullmatch(r"[a-z][a-z0-9_]{0,62}", setting)
                        or properties.get(setting, {}).get("type") != kind):
                    bb.fatal("%s: socket_activation %s must name a %s setting" % (pn, field, kind))

        page = manifest.get("page")
        if page is not None:
            if (not isinstance(page, dict)
                    or set(page) - {"title", "renderer", "entrypoint", "icon"}
                    or not {"title", "entrypoint"}.issubset(page)):
                bb.fatal("%s: extension page has invalid fields" % pn)
            if (not isinstance(page["title"], str) or not page["title"].strip()
                    or len(page["title"]) > 80):
                bb.fatal("%s: extension page title must contain 1 to 80 characters" % pn)
            page_renderer = page.get("renderer", "html")
            if page_renderer not in {"html", "layout", "vue", "web-component"}:
                bb.fatal("%s: unsupported extension page renderer" % pn)
            page_entrypoint = page["entrypoint"]
            wanted_suffix = {"html": ".html", "layout": ".json", "vue": ".js", "web-component": ".js"}[page_renderer]
            if (not isinstance(page_entrypoint, str)
                    or not page_entrypoint.startswith("web/")
                    or os.path.isabs(page_entrypoint)
                    or os.path.normpath(page_entrypoint) != page_entrypoint
                    or not page_entrypoint.endswith(wanted_suffix)):
                bb.fatal("%s: extension page entrypoint has the wrong renderer or path" % pn)
            if not os.path.isfile(os.path.join(payload_root, page_entrypoint)):
                bb.fatal("%s: extension page entrypoint is not packaged" % pn)
            if page_renderer in ("vue", "web-component"):
                with open(os.path.join(payload_root, page_entrypoint), encoding="utf-8") as source:
                    errors = onekvm_extension_page_registration_errors(extension_id, source.read())
                if errors:
                    bb.fatal("%s: %s" % (pn, "; ".join(errors)))
            icon = page.get("icon")
            validate_icon(icon, "page")

        toolbar = manifest.get("toolbar")
        if toolbar is not None:
            if (not isinstance(toolbar, dict)
                    or set(toolbar) - {"entrypoint"}
                    or "entrypoint" not in toolbar):
                bb.fatal("%s: extension toolbar has invalid fields" % pn)
            toolbar_entrypoint = toolbar["entrypoint"]
            if (not isinstance(toolbar_entrypoint, str)
                    or not toolbar_entrypoint.startswith("web/")
                    or os.path.isabs(toolbar_entrypoint)
                    or os.path.normpath(toolbar_entrypoint) != toolbar_entrypoint
                    or not toolbar_entrypoint.endswith(".js")):
                bb.fatal("%s: extension toolbar entrypoint must be a JavaScript file under web/" % pn)
            if not os.path.isfile(os.path.join(payload_root, toolbar_entrypoint)):
                bb.fatal("%s: extension toolbar entrypoint is not packaged" % pn)

        if "toolbox" in manifest:
            errors = onekvm_extension_toolbox_errors(manifest["toolbox"], payload_root)
            if errors:
                bb.fatal("%s: %s" % (pn, "; ".join(errors)))

        if "console" in manifest:
            for error in onekvm_extension_console_errors(manifest["console"], payload_root):
                bb.fatal("%s: %s" % (pn, error))

        shell = manifest.get("shell")
        if shell is not None:
            if (not isinstance(shell, dict)
                    or set(shell) - {"entrypoint"}
                    or "entrypoint" not in shell):
                bb.fatal("%s: extension shell contribution has invalid fields" % pn)
            shell_entrypoint = shell["entrypoint"]
            if (not isinstance(shell_entrypoint, str)
                    or not shell_entrypoint.startswith("web/")
                    or os.path.isabs(shell_entrypoint)
                    or os.path.normpath(shell_entrypoint) != shell_entrypoint
                    or not shell_entrypoint.endswith(".js")):
                bb.fatal("%s: extension shell entrypoint must be a JavaScript file under web/" % pn)
            if not os.path.isfile(os.path.join(payload_root, shell_entrypoint)):
                bb.fatal("%s: extension shell entrypoint is not packaged" % pn)

        capabilities = manifest.get("capabilities")
        allowed_capabilities = {
            "crypto",
            "extensions.contributions",
            "system.status",
            "video.encoded", "video.mjpeg", "video.encode", "video.configure", "video.ocr", "video.webrtc", "audio.encoded", "hid", "power",
            "video.edid.read", "video.edid.write",
            "camera.h264",
            "auth",
        }
        if not isinstance(capabilities, list) or any(
                not isinstance(value, str) or value not in allowed_capabilities
                for value in capabilities):
            bb.fatal("%s: manifest capabilities use an unsupported value" % pn)
        if len(capabilities) != len(set(capabilities)):
            bb.fatal("%s: duplicate manifest capability" % pn)
        if kind == "protocol" and not any(
                value.startswith("video.") or value.startswith("audio.")
                for value in capabilities):
            bb.fatal("%s: protocol extensions require a media capability" % pn)

        video = manifest.get("video")
        if video is not None:
            if (not isinstance(video, dict)
                    or set(video) != {"settings", "mode_select"}
                    or video.get("settings") != "all"
                    or not isinstance(video.get("mode_select"), list)
                    or not video["mode_select"]
                    or any(codec not in {"h264", "h265", "mjpeg"}
                           for codec in video["mode_select"])
                    or len(video["mode_select"]) != len(set(video["mode_select"]))):
                bb.fatal("%s: video requires settings=all and a unique mode_select codec list" % pn)
            if not any(value.startswith("video.") for value in capabilities):
                bb.fatal("%s: video settings require a video capability" % pn)

        schema = manifest.get("settings_schema")
        if (not isinstance(schema, dict) or schema.get("type") != "object"
                or schema.get("additionalProperties") is not False):
            bb.fatal("%s: settings_schema must be an object with additionalProperties=false" % pn)
        properties = schema.get("properties")
        if not isinstance(properties, dict):
            bb.fatal("%s: settings_schema properties are required" % pn)
        allowed_schema_keys = {"type", "additionalProperties", "required", "properties"}
        if set(schema) - allowed_schema_keys:
            bb.fatal("%s: settings_schema contains unsupported fields" % pn)

        def valid_number(value):
            return isinstance(value, (int, float)) and not isinstance(value, bool)

        def validate_label_i18n(label, title, translations):
            if (not isinstance(translations, dict)
                    or translations.get("default") != title):
                bb.fatal("%s: %s i18n.default must match title" % (pn, label))
            for locale, value in translations.items():
                if (locale != "default"
                        and not re.fullmatch(r"[a-z]{2,3}(?:[-_][A-Za-z0-9]{2,8})*", locale)):
                    bb.fatal("%s: %s has invalid locale %r" % (pn, label, locale))
                if not isinstance(value, str) or not value.strip() or len(value) > 80:
                    bb.fatal("%s: %s locale %s must contain 1 to 80 characters" %
                             (pn, label, locale))

        def validate_default(setting_name, prop, value):
            setting_type = prop["type"]
            if setting_type == "string":
                valid = isinstance(value, str)
                if valid and "maxLength" in prop:
                    valid = len(value) <= prop["maxLength"]
            elif setting_type == "boolean":
                valid = isinstance(value, bool)
            elif setting_type == "integer":
                valid = isinstance(value, int) and not isinstance(value, bool)
            else:
                valid = valid_number(value)
            if not valid:
                bb.fatal("%s: setting %s has a default of the wrong type" %
                         (pn, setting_name))
            if valid_number(value):
                if "minimum" in prop and value < prop["minimum"]:
                    bb.fatal("%s: setting %s default is below minimum" %
                             (pn, setting_name))
                if "maximum" in prop and value > prop["maximum"]:
                    bb.fatal("%s: setting %s default exceeds maximum" %
                             (pn, setting_name))

        setting_pattern = re.compile(r"[a-z][a-z0-9_]{0,62}")
        for setting_name, prop in properties.items():
            if not isinstance(setting_name, str) or not setting_pattern.fullmatch(setting_name):
                bb.fatal("%s: invalid setting name %r" % (pn, setting_name))
            if not isinstance(prop, dict):
                bb.fatal("%s: setting %s must be an object" % (pn, setting_name))
            allowed_property_keys = {
                "type", "title", "format", "default", "minimum", "maximum",
                "maxLength", "readOnly", "i18n", "enabled_when", "required_when", "enum",
            }
            if set(prop) - allowed_property_keys:
                bb.fatal("%s: setting %s contains unsupported fields" %
                         (pn, setting_name))
            if prop.get("type") not in {"string", "integer", "number", "boolean"}:
                bb.fatal("%s: setting %s has an unsupported type" % (pn, setting_name))
            title = prop.get("title")
            if not isinstance(title, str) or not title.strip() or len(title) > 80:
                bb.fatal("%s: setting %s title must contain 1 to 80 characters" %
                         (pn, setting_name))
            if "i18n" in prop:
                validate_label_i18n("setting %s" % setting_name, title, prop["i18n"])
            if prop.get("format", "") not in {"", "password", "address", "network-address", "path"}:
                bb.fatal("%s: setting %s has an unsupported format" %
                         (pn, setting_name))
            if "readOnly" in prop and not isinstance(prop["readOnly"], bool):
                bb.fatal("%s: setting %s readOnly must be boolean" %
                         (pn, setting_name))
            for bound in ("minimum", "maximum"):
                if bound in prop and not valid_number(prop[bound]):
                    bb.fatal("%s: setting %s %s must be numeric" %
                             (pn, setting_name, bound))
            if ("minimum" in prop and "maximum" in prop
                    and prop["minimum"] > prop["maximum"]):
                bb.fatal("%s: setting %s minimum exceeds maximum" %
                         (pn, setting_name))
            if "maxLength" in prop and (not isinstance(prop["maxLength"], int)
                    or isinstance(prop["maxLength"], bool)
                    or prop["maxLength"] < 1 or prop["maxLength"] > 4096):
                bb.fatal("%s: setting %s maxLength is out of range" %
                         (pn, setting_name))
            if "default" in prop:
                validate_default(setting_name, prop, prop["default"])
            if "enum" in prop:
                choices = prop["enum"]
                if not isinstance(choices, list) or not choices:
                    bb.fatal("%s: setting %s enum must be a non-empty array" %
                             (pn, setting_name))
                for choice in choices:
                    validate_default(setting_name, prop, choice)
                if len({json.dumps(choice, sort_keys=True) for choice in choices}) != len(choices):
                    bb.fatal("%s: setting %s enum contains duplicates" %
                             (pn, setting_name))
                if "default" in prop and prop["default"] not in choices:
                    bb.fatal("%s: setting %s default is not in enum" %
                             (pn, setting_name))

        if video is not None:
            codec_setting = properties.get("codec")
            if (not isinstance(codec_setting, dict)
                    or codec_setting.get("type") != "string"
                    or codec_setting.get("enum") != video["mode_select"]):
                bb.fatal("%s: video mode_select must match the codec setting enum" % pn)

        for setting_name, prop in properties.items():
            for condition_name in ("enabled_when", "required_when"):
                condition = prop.get(condition_name)
                if condition is None:
                    continue
                if (not isinstance(condition, dict)
                        or set(condition) != {"field", "equals"}
                        or not isinstance(condition["field"], str)
                        or condition["field"] == setting_name
                        or condition["field"] not in properties):
                    bb.fatal("%s: setting %s %s is invalid" %
                             (pn, setting_name, condition_name))
                validate_default(condition["field"], properties[condition["field"]],
                                 condition["equals"])

        required = schema.get("required", [])
        if not isinstance(required, list) or any(
                not isinstance(value, str) or value not in properties
                for value in required):
            bb.fatal("%s: required settings must reference declared properties" % pn)
        if len(required) != len(set(required)):
            bb.fatal("%s: duplicate required setting" % pn)
        for setting_name in required:
            if "default" not in properties[setting_name]:
                bb.fatal("%s: required setting %s must define a default" %
                         (pn, setting_name))

        if page is not None and page_renderer == "layout":
            layout_path = os.path.join(payload_root, page_entrypoint)
            if os.path.getsize(layout_path) > 64 * 1024:
                bb.fatal("%s: extension layout exceeds 64 KiB" % pn)
            try:
                with open(layout_path, "r", encoding="utf-8") as source:
                    layout = json.load(source)
            except (OSError, ValueError) as error:
                bb.fatal("%s: invalid extension layout: %s" % (pn, error))
            if (not isinstance(layout, dict)
                    or set(layout) != {"version", "columns", "sections"}
                    or layout.get("version") != 1
                    or layout.get("columns") not in {1, 2}
                    or not isinstance(layout.get("sections"), list)
                    or not 1 <= len(layout["sections"]) <= 32):
                bb.fatal("%s: extension layout document is invalid" % pn)
            layout_settings = set()
            for section in layout["sections"]:
                if (not isinstance(section, dict)
                        or set(section) != {"title", "i18n", "columns", "settings"}
                        or not isinstance(section.get("title"), str)
                        or not section["title"].strip() or len(section["title"]) > 80
                        or section.get("columns") not in {1, 2}
                        or not isinstance(section.get("settings"), list)
                        or not 1 <= len(section["settings"]) <= 64):
                    bb.fatal("%s: extension layout section is invalid" % pn)
                validate_label_i18n("layout section", section["title"], section["i18n"])
                for setting_name in section["settings"]:
                    if (not isinstance(setting_name, str)
                            or setting_name not in properties
                            or setting_name in layout_settings):
                        bb.fatal("%s: extension layout has an unknown or duplicate setting" % pn)
                    if "i18n" not in properties[setting_name]:
                        bb.fatal("%s: layout setting %s requires i18n.default" %
                                 (pn, setting_name))
                    layout_settings.add(setting_name)

        secret_fields = manifest.get("secret_fields")
        if not isinstance(secret_fields, list) or len(secret_fields) != len(set(secret_fields)):
            bb.fatal("%s: secret_fields must be a unique string array" % pn)
        for pointer in secret_fields:
            setting_name = pointer[1:] if isinstance(pointer, str) and pointer.startswith("/") else ""
            prop = properties.get(setting_name)
            if (pointer != "/" + setting_name or not prop
                    or prop.get("type") != "string" or prop.get("format") != "password"):
                bb.fatal("%s: invalid secret field %r" % (pn, pointer))

        if not ((onekvm_extension_browser_only(manifest) or onekvm_extension_data_only(manifest))
                and "resource_limits" not in manifest and not manifest.get("healthcheck")):
            limits = manifest.get("resource_limits")
            if not isinstance(limits, dict) or set(limits) != {
                    "memory_max", "cpu_quota", "tasks_max", "limit_nofile"}:
                bb.fatal("%s: all resource_limits fields are required" % pn)
            unrestricted = "host-unrestricted" in manifest.get("permissions", [])
            if unrestricted:
                if limits != {"memory_max": "", "cpu_quota": "", "tasks_max": 0, "limit_nofile": 0}:
                    bb.fatal("%s: host-unrestricted resource_limits must be empty or zero" % pn)
            else:
                if not isinstance(limits["memory_max"], str) or not re.fullmatch(
                        r"[1-9][0-9]*(K|M|G)", limits["memory_max"]):
                    bb.fatal("%s: invalid memory_max" % pn)
                if not isinstance(limits["cpu_quota"], str) or not re.fullmatch(
                        r"[1-9][0-9]{0,2}%", limits["cpu_quota"]):
                    bb.fatal("%s: invalid cpu_quota" % pn)
                if (not isinstance(limits["tasks_max"], int) or isinstance(limits["tasks_max"], bool)
                        or limits["tasks_max"] < 1 or limits["tasks_max"] > 4096):
                    bb.fatal("%s: tasks_max is out of range" % pn)
                if (not isinstance(limits["limit_nofile"], int)
                        or isinstance(limits["limit_nofile"], bool)
                        or limits["limit_nofile"] < 1 or limits["limit_nofile"] > 1048576):
                    bb.fatal("%s: limit_nofile is out of range" % pn)

    lifecycle = manifest.get("lifecycle", {})
    if not isinstance(lifecycle, dict) or set(lifecycle) - {"enable", "disable"}:
        bb.fatal("%s: lifecycle may contain only enable and disable hooks" % pn)
    for action, command in lifecycle.items():
        if (not isinstance(command, list) or not command
                or any(not isinstance(argument, str) or not argument or "\0" in argument
                       for argument in command)):
            bb.fatal("%s: lifecycle %s must be a non-empty command array" %
                     (pn, action))
        hook_entrypoint = os.path.normpath(command[0])
        if os.path.isabs(command[0]) or hook_entrypoint.startswith(".."):
            bb.fatal("%s: lifecycle %s executable escapes extension root" %
                     (pn, action))
        hook_path = os.path.join(payload_root, hook_entrypoint)
        if (not os.path.isfile(hook_path)
                or not os.stat(hook_path).st_mode & stat.S_IXUSR):
            bb.fatal("%s: lifecycle %s executable is not packaged or executable" %
                     (pn, action))

    controller = manifest.get("controller")
    if "stop_timeout_seconds" in manifest:
        stop_timeout = manifest["stop_timeout_seconds"]
        if (api_version != 2 or controller is None
                or type(stop_timeout) is not int or not 1 <= stop_timeout <= 25):
            bb.fatal("%s: stop_timeout_seconds requires a v2 controller and a timeout from 1 to 25 seconds" % pn)
    methods_value = manifest.get("methods", [])
    if controller is not None:
        if (not isinstance(controller, dict)
                or set(controller) - {"runtime", "entrypoint", "arguments", "timeout_seconds"}
                or not {"runtime", "entrypoint", "timeout_seconds"}.issubset(controller)
                or controller.get("runtime") != "executable"):
            bb.fatal("%s: controller must declare the executable runtime, entrypoint, and timeout" % pn)
        controller_entrypoint = controller.get("entrypoint")
        if (not isinstance(controller_entrypoint, str) or not controller_entrypoint
                or os.path.isabs(controller_entrypoint)
                or os.path.normpath(controller_entrypoint).startswith("..")):
            bb.fatal("%s: controller entrypoint escapes extension root" % pn)
        controller_path = os.path.join(payload_root, os.path.normpath(controller_entrypoint))
        if (not os.path.isfile(controller_path)
                or not os.stat(controller_path).st_mode & stat.S_IXUSR):
            bb.fatal("%s: controller entrypoint is not packaged or executable" % pn)
        controller_arguments = controller.get("arguments", [])
        if (not isinstance(controller_arguments, list)
                or any(not isinstance(argument, str) or not argument or "\0" in argument
                       for argument in controller_arguments)):
            bb.fatal("%s: controller arguments must be non-empty strings" % pn)
        controller_timeout = controller.get("timeout_seconds")
        if (not isinstance(controller_timeout, int) or isinstance(controller_timeout, bool)
                or controller_timeout < 1 or controller_timeout > 30):
            bb.fatal("%s: controller timeout_seconds must be between 1 and 30" % pn)
        if lifecycle:
            bb.fatal("%s: controller extensions cannot declare legacy lifecycle hooks" % pn)
    if isinstance(methods_value, dict):
        methods = []
        for method_name, method in methods_value.items():
            if not isinstance(method, dict):
                bb.fatal("%s: public method %r is invalid" % (pn, method_name))
            normalized = dict(method)
            normalized["name"] = method_name
            methods.append(normalized)
    elif isinstance(methods_value, list):
        methods = methods_value
    else:
        bb.fatal("%s: methods must be an array or legacy object" % pn)

    method_names = set()
    has_command_methods = False
    for method in methods:
        allowed_method_keys = {
            "name", "command", "args", "timeout_seconds", "available_when_disabled",
            "writes_userdata",
        }
        method_name = method.get("name") if isinstance(method, dict) else None
        if (not isinstance(method, dict) or set(method) - allowed_method_keys
                or not isinstance(method_name, str)
                or not re.fullmatch(r"[a-z][a-z0-9_]{0,62}", method_name)
                or method_name in method_names
                or not isinstance(method.get("writes_userdata", False), bool)
                or ("available_when_disabled" in method
                    and not isinstance(method["available_when_disabled"], bool))):
            bb.fatal("%s: public method %r is invalid" % (pn, method_name))
        method_names.add(method_name)
        method_command = method.get("command", [])
        declared_permissions = manifest.get("permissions")
        if (method.get("writes_userdata") and isinstance(declared_permissions, list)
                and "opkg-admin" in declared_permissions):
            bb.fatal("%s: method %s cannot use writes_userdata with opkg-admin" %
                     (pn, method_name))
        if (not isinstance(method_command, list)
                or any(not isinstance(value, str) or not value or "\0" in value
                       for value in method_command)):
            bb.fatal("%s: method %s command must be a non-empty string array" %
                     (pn, method_name))
        if method_command:
            has_command_methods = True
            if controller is not None:
                bb.fatal("%s: method %s cannot declare command with controller" %
                         (pn, method_name))
            command_path = os.path.normpath(method_command[0])
            if (os.path.isabs(method_command[0]) or command_path.startswith("..")
                    or not os.path.isfile(os.path.join(payload_root, command_path))
                    or not os.stat(os.path.join(payload_root, command_path)).st_mode & stat.S_IXUSR):
                bb.fatal("%s: method %s command is not packaged or executable" %
                         (pn, method_name))
            timeout = method.get("timeout_seconds", 10)
            auth_provider = manifest.get("auth_provider") or {}
            auth_methods = set()
            if isinstance(auth_provider, dict):
                for key in ("method", "cancel_method"):
                    name = auth_provider.get(key)
                    if isinstance(name, str) and name:
                        auth_methods.add(name)
            max_timeout = 120 if method_name in auth_methods else 30
            if (not isinstance(timeout, int) or isinstance(timeout, bool)
                    or timeout < 1 or timeout > max_timeout):
                bb.fatal("%s: method %s timeout must be between 1 and %s seconds" %
                         (pn, method_name, max_timeout))
        elif controller is None:
            bb.fatal("%s: method %s requires command or controller" %
                     (pn, method_name))

        method_args = method.get("args", [])
        if not isinstance(method_args, list):
            bb.fatal("%s: method %s args must be an array" % (pn, method_name))
        argument_names = set()
        optional_seen = False
        for argument in method_args:
            if (not isinstance(argument, dict)
                    or set(argument) - {"name", "type", "required", "secret"}
                    or set(argument) - {"secret"} != {"name", "type", "required"}):
                bb.fatal("%s: method %s has an invalid argument" % (pn, method_name))
            argument_name = argument["name"]
            argument_type = argument["type"]
            required_argument = argument["required"]
            secret_argument = argument.get("secret", False)
            if (not isinstance(argument_name, str)
                    or not re.fullmatch(r"[a-z][a-z0-9_]{0,62}", argument_name)
                    or argument_name in argument_names
                    or argument_type not in {"string", "integer", "number", "boolean"}
                    or not isinstance(required_argument, bool)
                    or not isinstance(secret_argument, bool)
                    or (secret_argument and argument_type != "string")):
                bb.fatal("%s: method %s argument %r is invalid" %
                         (pn, method_name, argument_name))
            if not secret_argument and optional_seen and required_argument:
                bb.fatal("%s: method %s required argument follows an optional argument" %
                         (pn, method_name))
            if not secret_argument:
                optional_seen = optional_seen or not required_argument
            argument_names.add(argument_name)

    entrypoint = manifest.get("entrypoint", "")
    if not isinstance(entrypoint, str) or (entrypoint and os.path.isabs(entrypoint)):
        bb.fatal("%s: manifest entrypoint must be a relative path" % pn)
    if entrypoint:
        normalized_entrypoint = os.path.normpath(entrypoint)
        if normalized_entrypoint == ".." or normalized_entrypoint.startswith(".." + os.sep):
            bb.fatal("%s: manifest entrypoint escapes extension root" % pn)
        entrypoint_path = os.path.join(payload_root, normalized_entrypoint)
        if (not os.path.isfile(entrypoint_path)
                or not os.stat(entrypoint_path).st_mode & stat.S_IXUSR):
            bb.fatal("%s: entrypoint %s is not packaged or executable" % (pn, entrypoint))
    elif (not has_command_methods and manifest.get("kind") != "environment"
            and not onekvm_extension_data_only(manifest)):
        bb.fatal("%s: entrypoint is required unless the extension is data-only or declares commands" % pn)

    def valid_contribution_id(value):
        return isinstance(value, str) and re.fullmatch(r"[a-z0-9][a-z0-9-]{0,62}", value)

    def valid_point_id(value):
        return (isinstance(value, str) and value.count(".") == 1
                and all(valid_contribution_id(part) for part in value.split(".")))

    def valid_point_version(value):
        return isinstance(value, int) and not isinstance(value, bool) and 0 < value <= 0xffffffff

    extension_points = manifest.get("extension_points", [])
    if not isinstance(extension_points, list):
        bb.fatal("%s: extension_points must be an array" % pn)
    point_ids = set()
    for point in extension_points:
        if (not isinstance(point, dict) or set(point) - {"id", "version", "aliases"}
                or not valid_point_id(point.get("id"))
                or not valid_point_version(point.get("version"))
                or point["id"] in point_ids):
            bb.fatal("%s: invalid or duplicate extension point" % pn)
        point_ids.add(point["id"])
        aliases = point.get("aliases", [])
        if not isinstance(aliases, list):
            bb.fatal("%s: extension point aliases must be an array" % pn)
        for alias in aliases:
            if not valid_point_id(alias) or alias in point_ids:
                bb.fatal("%s: invalid or duplicate extension point alias" % pn)
            point_ids.add(alias)

    contributions = manifest.get("contributions", [])
    if not isinstance(contributions, list):
        bb.fatal("%s: contributions must be an array" % pn)
    contribution_ids = set()
    for contribution in contributions:
        if (not isinstance(contribution, dict)
                or set(contribution) - {"point", "id", "version", "data", "method"}
                or not valid_point_id(contribution.get("point"))
                or not valid_contribution_id(contribution.get("id"))
                or not valid_point_version(contribution.get("version"))):
            bb.fatal("%s: invalid contribution" % pn)
        identity = contribution["point"], contribution["id"]
        method = contribution.get("method", "")
        if (identity in contribution_ids or not isinstance(method, str)
                or (method and method not in method_names)):
            bb.fatal("%s: duplicate contribution or undeclared contribution method" % pn)
        contribution_ids.add(identity)
        if len(json.dumps(contribution.get("data"), ensure_ascii=False,
                          separators=(",", ":")).encode("utf-8")) > 16384:
            bb.fatal("%s: contribution data exceeds 16 KiB" % pn)

    permissions = manifest.get("permissions")
    allowed_permissions = {
        "network", "network-info", "network-admin", "opkg-admin", "container-admin", "host-root", "host-unrestricted", "device-crypto", "device-video", "npu", "npu-models", "device-kvm", "device-hid", "device-i2c", "device-fb", "gpio", "storage-continuous-write", "storage-transaction-write",
    }
    if not isinstance(permissions, list) or any(
            not isinstance(permission, str) or permission not in allowed_permissions
            for permission in permissions):
        bb.fatal("%s: manifest permissions must use the approved permission set" % pn)
    if len(permissions) != len(set(permissions)):
        bb.fatal("%s: duplicate manifest permission" % pn)
    storage_permissions = {"storage-continuous-write", "storage-transaction-write"}.intersection(permissions)
    if len(storage_permissions) != int(manifest.get("manifest_version") == 2) or (storage_permissions and api_version != 2):
        bb.fatal("%s: manifest_version 2 and api_version 2 require exactly one storage write permission" % pn)
    if "settings_output" in manifest and (
            manifest["settings_output"] != "runtime" or "storage-transaction-write" not in permissions):
        bb.fatal("%s: settings_output must be runtime and requires storage-transaction-write" % pn)
    if api_version == 2 and manifest.get("kind") == "protocol":
        if "network" not in permissions or any(
                (permission.startswith("device-") and permission != "device-crypto") or permission in {"gpio", "network-admin", "opkg-admin", "container-admin", "host-root", "host-unrestricted"}
                for permission in permissions):
            bb.fatal("%s: protocol extensions require network access; only the native crypto backend device permission is allowed" % pn)

    healthcheck = manifest.get("healthcheck")
    if healthcheck is not None:
        if not isinstance(healthcheck, dict) or healthcheck.get("type") != "exec":
            bb.fatal("%s: healthcheck must use exec" % pn)
        command = healthcheck.get("command")
        if not isinstance(command, list) or not command or any(
                not isinstance(argument, str) or not argument for argument in command):
            bb.fatal("%s: healthcheck command must be a non-empty string array" % pn)
        health_entrypoint = os.path.normpath(command[0])
        if os.path.isabs(command[0]) or health_entrypoint.startswith(".."):
            bb.fatal("%s: healthcheck command escapes extension root" % pn)
        if not os.path.isfile(os.path.join(payload_root, health_entrypoint)):
            bb.fatal("%s: healthcheck executable is not packaged" % pn)
        timeout = healthcheck.get("timeout_seconds")
        if not isinstance(timeout, int) or timeout < 1 or timeout > 60:
            bb.fatal("%s: healthcheck timeout_seconds must be between 1 and 60" % pn)
