#!/usr/bin/env python3
"""Check and update the Linux kernel.org LTS pin."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
KERNEL_FILE = ROOT / "meta-onekvm-bsp" / "recipes-kernel" / "linux" / "linux-onekvm-lts.inc"
RELEASES_URL = "https://www.kernel.org/releases.json"
CHECKSUMS_URL = "https://cdn.kernel.org/pub/linux/kernel/v6.x/sha256sums.asc"
CHECKSUMS_FALLBACK_URL = "https://www.kernel.org/pub/linux/kernel/v6.x/sha256sums.asc"
VERSION_RE = re.compile(r"^(?P<major>\d+)\.(?P<minor>\d+)\.(?P<patch>\d+)$")
SHA_RE = re.compile(r"^[0-9a-f]{64}$")


class UpdateCheckError(RuntimeError):
    """An upstream response could not be used safely."""


class MissingChecksum(UpdateCheckError):
    """The checksum list has no entry for the requested archive."""


def parse_version(version: str) -> tuple[int, int, int]:
    match = VERSION_RE.fullmatch(version.strip())
    if not match:
        raise UpdateCheckError(f"unsupported Linux version {version!r}")
    return tuple(int(match.group(name)) for name in ("major", "minor", "patch"))


def parse_kernel_pin(path: Path) -> tuple[str, str]:
    text = path.read_text()
    version = re.search(r'^LINUX_VERSION\s*=\s*"([^"]+)"\s*$', text, re.MULTILINE)
    checksum = re.search(r'^SRC_URI\[sha256sum\]\s*=\s*"([^"]+)"\s*$', text, re.MULTILINE)
    if not version or not checksum:
        raise UpdateCheckError(f"{path}: missing LINUX_VERSION or SRC_URI[sha256sum]")
    current = version.group(1)
    parse_version(current)
    if not SHA_RE.fullmatch(checksum.group(1)):
        raise UpdateCheckError(f"{path}: invalid SHA-256 checksum")
    return current, checksum.group(1)


def parse_releases(payload: str | bytes, series: str) -> str:
    try:
        data = json.loads(payload)
    except (TypeError, json.JSONDecodeError) as exc:
        raise UpdateCheckError(f"invalid releases.json: {exc}") from exc
    if not isinstance(data, dict) or not isinstance(data.get("releases"), list):
        raise UpdateCheckError("invalid releases.json: releases is not a list")
    candidates: list[tuple[tuple[int, int, int], str]] = []
    for release in data["releases"]:
        if not isinstance(release, dict) or not isinstance(release.get("version"), str):
            continue
        version = release["version"]
        if not version.startswith(series + "."):
            continue
        try:
            parsed = parse_version(version)
        except UpdateCheckError:
            continue
        if release.get("moniker") in ("stable", "longterm", "eol") or "moniker" not in release:
            candidates.append((parsed, version))
    if not candidates:
        raise UpdateCheckError(f"no Linux {series}.x release found")
    return max(candidates)[1]


def parse_sha256sums(payload: str | bytes, version: str) -> str:
    if isinstance(payload, bytes):
        payload = payload.decode("utf-8", errors="replace")
    filename = f"linux-{version}.tar.xz"
    for line in payload.splitlines():
        fields = line.split()
        if not fields or fields[-1].removeprefix("*") != filename:
            continue
        if len(fields) != 2 or not SHA_RE.fullmatch(fields[0]):
            raise UpdateCheckError(f"invalid SHA-256 checksum for {filename}")
        return fields[0]
    raise MissingChecksum(f"SHA-256 checksum for {filename} is missing")


def fetch_text(url: str) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": "onekvm-upstream-update-check/1"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read().decode("utf-8")


def update_kernel_file(path: Path, version: str, checksum: str) -> None:
    if not SHA_RE.fullmatch(checksum):
        raise UpdateCheckError("refusing to write an invalid SHA-256 checksum")
    text = path.read_text()
    text, count_version = re.subn(
        r'^(LINUX_VERSION\s*=\s*")[^"]+("\s*(?:#.*)?)$', rf"\g<1>{version}\g<2>", text, count=1, flags=re.MULTILINE
    )
    text, count_checksum = re.subn(
        r'^(SRC_URI\[sha256sum\]\s*=\s*")[^"]+("\s*(?:#.*)?)$', rf"\g<1>{checksum}\g<2>", text, count=1, flags=re.MULTILINE
    )
    if not count_version or not count_checksum:
        raise UpdateCheckError(f"{path}: missing update pin")
    path.write_text(text)


def release_checksum(latest: str, current: str, current_sha: str) -> str:
    """Return an empty digest only while both lists lag a new release."""
    cdn = fetch_text(CHECKSUMS_URL)
    try:
        return parse_sha256sums(cdn, latest)
    except MissingChecksum as exc:
        print(f"{exc}, checking www.kernel.org", file=sys.stderr)

    fallback = fetch_text(CHECKSUMS_FALLBACK_URL)
    try:
        return parse_sha256sums(fallback, latest)
    except MissingChecksum:
        if parse_version(latest) <= parse_version(current):
            raise
        # Both lists must still confirm the pinned archive. Empty or invalid
        # responses must not turn a failed check into a successful skip.
        for payload in (cdn, fallback):
            if parse_sha256sums(payload, current) != current_sha:
                raise UpdateCheckError(f"SHA-256 mismatch for linux-{current}.tar.xz")
        return ""


def check(path: Path = KERNEL_FILE) -> dict[str, object]:
    current, current_sha = parse_kernel_pin(path)
    series = ".".join(current.split(".")[:2])
    latest = parse_releases(fetch_text(RELEASES_URL), series)
    checksum = release_checksum(latest, current, current_sha)
    if latest == current and checksum != current_sha:
        raise UpdateCheckError(f"SHA-256 mismatch for linux-{current}.tar.xz")
    return {"current": current, "current_sha256": current_sha, "latest": latest, "sha256": checksum,
            "update": bool(checksum) and parse_version(latest) > parse_version(current)}


def _write_outputs(result: dict[str, object]) -> None:
    notice = ""
    if not result["sha256"]:
        notice = ("Skipped update because neither kernel.org checksum list contains "
                  f"linux-{result['latest']}.tar.xz yet. The next scheduled check will retry.")
        print(notice)
    output_file = os.environ.get("GITHUB_OUTPUT")
    if output_file:
        with open(output_file, "a", encoding="utf-8") as stream:
            stream.write(f"update={'true' if result['update'] else 'false'}\n")
            for key in ("current", "latest", "sha256"):
                stream.write(f"{key}={result[key]}\n")
    summary_file = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_file:
        Path(summary_file).write_text(
            "## Linux 6.18 LTS update\n\n"
            "| Current | Latest | SHA-256 |\n| --- | --- | --- |\n"
            f"| `{result['current']}` | `{result['latest']}` | `{result['sha256'] or 'pending'}` |\n"
            + (f"\n{notice}\n" if notice else "")
        )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="check upstream release")
    parser.add_argument("--update", action="store_true", help="update the recipe in place")
    args = parser.parse_args(argv)
    if args.check == args.update:
        parser.error("choose exactly one of --check or --update")
    try:
        result = check()
        _write_outputs(result)
        print(f"update={'true' if result['update'] else 'false'}")
        print(f"current={result['current']}")
        print(f"latest={result['latest']}")
        print(f"sha256={result['sha256']}")
        if args.update and result["update"]:
            update_kernel_file(KERNEL_FILE, str(result["latest"]), str(result["sha256"]))
            print(f"Updated {KERNEL_FILE}")
        return 0
    except (OSError, UpdateCheckError, urllib.error.URLError) as exc:
        print(f"check-kernel-updates: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
