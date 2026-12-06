#!/usr/bin/env python3
"""Embed extension icons and Installed-Size into signed feed Packages files.

opkg-make-index only copies control metadata. Older extension IPKs omit the
icon field even though logo assets live in data.tar.gz. Companion runtime
IPKs (netbird, frpc, ...) also often omit Installed-Size. Marketplace size
math walks Depends and Recommends across all channels, so this fills unpacked
size for that closure without opening every IPK in the main feed.
"""

from __future__ import annotations

import base64
import gzip
import io
import json
import os
import re
import sys
import tarfile
from pathlib import Path

# Matches the extension host: package icons show at most about 28 px wide.
MAX_ICON_BYTES = 16 * 1024
MAX_ICON_PIXELS = 128
ICON_FIELD = "X-OneKVM-Extension-Icon"


def _open_tar(member: bytes) -> tarfile.TarFile:
    if member[:2] == b"\x1f\x8b":
        return tarfile.open(fileobj=io.BytesIO(gzip.decompress(member)), mode="r:")
    if member[:6] == b"\xfd7zXZ\x00":
        import lzma

        return tarfile.open(fileobj=io.BytesIO(lzma.decompress(member)), mode="r:")
    return tarfile.open(fileobj=io.BytesIO(member), mode="r:")


def _ar_members(ipk: Path) -> dict[str, bytes]:
    data = ipk.read_bytes()
    if not data.startswith(b"!<arch>\n"):
        raise ValueError(f"{ipk}: not an ar archive")
    offset = 8
    members: dict[str, bytes] = {}
    while offset + 60 <= len(data):
        header = data[offset : offset + 60]
        offset += 60
        name = header[0:16].decode("ascii", "replace").strip()
        size = int(header[48:58].decode("ascii", "replace").strip())
        payload = data[offset : offset + size]
        offset += size + (size & 1)
        members[name.rstrip("/")] = payload
    return members


def _manifest_and_files(ipk: Path) -> tuple[dict, dict[str, bytes]]:
    members = _ar_members(ipk)
    data_blob = members.get("data.tar.gz") or members.get("data.tar.xz")
    if data_blob is None:
        for key in members:
            if key.startswith("data.tar"):
                data_blob = members[key]
                break
    if data_blob is None:
        raise ValueError(f"{ipk}: missing data archive")
    files: dict[str, bytes] = {}
    manifest = None
    with _open_tar(data_blob) as archive:
        for entry in archive:
            if not entry.isfile():
                continue
            name = entry.name.lstrip("./")
            payload = archive.extractfile(entry)
            if payload is None:
                continue
            content = payload.read()
            files[name] = content
            if name.endswith("/manifest.json") or name == "manifest.json":
                manifest = json.loads(content.decode("utf-8"))
    if not isinstance(manifest, dict):
        raise ValueError(f"{ipk}: manifest.json missing")
    return manifest, files


def data_unpacked_size(ipk: Path) -> int:
    members = _ar_members(ipk)
    data_blob = members.get("data.tar.gz") or members.get("data.tar.xz")
    if data_blob is None:
        for key in members:
            if key.startswith("data.tar"):
                data_blob = members[key]
                break
    if data_blob is None:
        return 0
    total = 0
    with _open_tar(data_blob) as archive:
        for entry in archive:
            if entry.isfile():
                total += max(int(entry.size), 0)
    return total


def icon_pixel_size(content: bytes) -> tuple[int, int] | None:
    """Pixel size from a PNG or WebP header."""
    if content[:8] == b"\x89PNG\r\n\x1a\n" and content[12:16] == b"IHDR" and len(content) >= 24:
        return (int.from_bytes(content[16:20], "big"), int.from_bytes(content[20:24], "big"))
    if content[:4] != b"RIFF" or content[8:12] != b"WEBP":
        return None
    chunk = content[12:16]
    if chunk == b"VP8 " and len(content) >= 30:
        return (
            int.from_bytes(content[26:28], "little") & 0x3FFF,
            int.from_bytes(content[28:30], "little") & 0x3FFF,
        )
    if chunk == b"VP8L" and len(content) >= 25:
        bits = int.from_bytes(content[21:25], "little")
        return ((bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1)
    if chunk == b"VP8X" and len(content) >= 30:
        return (
            int.from_bytes(content[24:27], "little") + 1,
            int.from_bytes(content[27:30], "little") + 1,
        )
    return None


def icon_fits(suffix: str, content: bytes) -> bool:
    if not 0 < len(content) <= MAX_ICON_BYTES:
        return False
    if suffix == ".svg":
        return True
    size = icon_pixel_size(content)
    return size is not None and all(1 <= side <= MAX_ICON_PIXELS for side in size)


def icon_field_fits(value: str) -> bool:
    prefixes = {
        "data:image/svg+xml;base64,": ".svg",
        "data:image/png;base64,": ".png",
        "data:image/webp;base64,": ".webp",
    }
    for prefix, suffix in prefixes.items():
        if value.startswith(prefix):
            try:
                content = base64.b64decode(value[len(prefix) :], validate=True)
            except ValueError:
                return False
            return icon_fits(suffix, content)
    return False


def icon_data_url(ipk: Path) -> str:
    manifest, files = _manifest_and_files(ipk)
    icon = manifest.get("icon")
    if not isinstance(icon, dict):
        page = manifest.get("page")
        if isinstance(page, dict):
            icon = page.get("icon")
    if not isinstance(icon, dict) or icon.get("source") != "custom":
        return ""
    relative = icon.get("path")
    if not isinstance(relative, str) or not relative:
        return ""
    extension_id = manifest.get("id")
    version = manifest.get("version")
    if not isinstance(extension_id, str) or not isinstance(version, str):
        return ""
    target = f"data/onekvm/apps/{extension_id}/{version}/{relative}"
    content = files.get(target)
    suffix = Path(relative).suffix.lower()
    mime = {".svg": "image/svg+xml", ".png": "image/png", ".webp": "image/webp"}.get(suffix)
    if not mime or content is None or not icon_fits(suffix, content):
        return ""
    return f"data:{mime};base64,{base64.b64encode(content).decode('ascii')}"


def parse_packages(text: str) -> list[dict[str, str]]:
    paragraphs = []
    for block in re.split(r"\n\n+", text.strip() + "\n"):
        if not block.strip():
            continue
        fields: dict[str, str] = {}
        key = None
        for line in block.splitlines():
            if not line:
                continue
            if line[:1] in (" ", "\t") and key is not None:
                fields[key] += "\n" + line[1:]
                continue
            if ":" not in line:
                continue
            key, value = line.split(":", 1)
            fields[key.strip()] = value.lstrip()
        if fields:
            paragraphs.append(fields)
    return paragraphs


def format_packages(paragraphs: list[dict[str, str]]) -> str:
    order_hint = (
        "Package",
        "Version",
        "Depends",
        "Section",
        "Architecture",
        "Installed-Size",
        "Filename",
        "Size",
        "MD5Sum",
        "SHA256sum",
        "Description",
    )
    chunks = []
    for fields in paragraphs:
        keys = [key for key in order_hint if key in fields]
        keys.extend(sorted(key for key in fields if key not in order_hint))
        lines = []
        for key in keys:
            value = fields[key]
            first, *rest = value.split("\n")
            lines.append(f"{key}: {first}")
            lines.extend(f" {part}" for part in rest)
        chunks.append("\n".join(lines))
    return "\n\n".join(chunks) + ("\n" if chunks else "")


def parse_depends(value: str) -> list[str]:
    names = []
    for field in value.split(","):
        for alternative in field.split("|"):
            name = alternative.strip().split(" ", 1)[0].split("(", 1)[0].strip()
            if name and name not in names:
                names.append(name)
    return names


def needed_packages(paragraphs: list[dict[str, str]]) -> set[str]:
    # Enrich every possible alternative/provider. Selection and the exclusion
    # of already installed packages happen on the device, using its opkg state.
    providers: dict[str, list[dict[str, str]]] = {}
    for fields in paragraphs:
        for name in [fields.get("Package", ""), *parse_depends(fields.get("Provides", ""))]:
            if name:
                providers.setdefault(name, []).append(fields)
    needed: set[str] = set()
    stack = [
        fields.get("Package", "")
        for fields in paragraphs
        if fields.get("Package", "").startswith("onekvm-extension-")
    ]
    while stack:
        name = stack.pop()
        if not name or name in needed:
            continue
        needed.add(name)
        for fields in providers.get(name, []):
            needed.add(fields["Package"])
            for key in ("Pre-Depends", "Depends", "Recommends"):
                for dep in parse_depends(fields.get(key, "")):
                    if dep not in needed:
                        stack.append(dep)
    return needed


def package_directories(path: Path) -> list[Path]:
    if (path / "Packages").is_file():
        return [path]
    return sorted(
        child
        for child in path.iterdir()
        if child.is_dir() and (child / "Packages").is_file()
    )


def enrich_directory(directory: Path, paragraphs: list[dict[str, str]], needed: set[str]) -> int:
    packages_path = directory / "Packages"
    by_filename = {
        fields.get("Filename", ""): fields
        for fields in paragraphs
        if fields.get("Filename")
    }
    updated = 0
    for ipk in sorted(directory.glob("*.ipk")):
        fields = by_filename.get(ipk.name)
        if fields is None:
            continue
        package = fields.get("Package", "")
        changed = False
        if fields.get(ICON_FIELD) and not icon_field_fits(fields[ICON_FIELD]):
            # Older packages carried larger icons; devices show the default icon instead.
            del fields[ICON_FIELD]
            changed = True
        if package.startswith("onekvm-extension-") and not fields.get(ICON_FIELD):
            try:
                data_url = icon_data_url(ipk)
            except Exception as error:  # noqa: BLE001 - keep publishing other packages
                print(f"warn: {ipk.name}: {error}", file=sys.stderr)
            else:
                if data_url:
                    fields[ICON_FIELD] = data_url
                    changed = True
        if package in needed and not fields.get("Installed-Size"):
            try:
                unpacked = data_unpacked_size(ipk)
            except Exception as error:  # noqa: BLE001 - keep publishing other packages
                print(f"warn: {ipk.name}: installed size: {error}", file=sys.stderr)
            else:
                if unpacked:
                    fields["Installed-Size"] = str(unpacked)
                    changed = True
        if changed:
            updated += 1
    if updated:
        packages_path.write_text(format_packages(paragraphs), encoding="utf-8")
        gz_path = directory / "Packages.gz"
        # gzip.open() on some Python builds omits mtime=; GzipFile keeps
        # deterministic headers for feed signing/CDN cache friendliness.
        with open(gz_path, "wb") as raw:
            with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as handle:
                handle.write(packages_path.read_bytes())
    return updated


def enrich_feed(path: Path) -> int:
    directories = package_directories(path)
    if not directories:
        return 0
    dir_paragraphs: list[tuple[Path, list[dict[str, str]]]] = []
    all_paragraphs: list[dict[str, str]] = []
    for directory in directories:
        paragraphs = parse_packages((directory / "Packages").read_text(encoding="utf-8"))
        dir_paragraphs.append((directory, paragraphs))
        all_paragraphs.extend(paragraphs)
    needed = needed_packages(all_paragraphs)
    updated = 0
    for directory, paragraphs in dir_paragraphs:
        updated += enrich_directory(directory, paragraphs, needed)
    return updated


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(f"usage: {argv[0]} FEED_DIR", file=sys.stderr)
        return 2
    directory = Path(argv[1])
    if not directory.is_dir():
        print(f"missing feed directory: {directory}", file=sys.stderr)
        return 1
    updated = enrich_feed(directory)
    print(f"enriched {updated} package field(s) in {directory}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
