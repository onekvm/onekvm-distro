#!/usr/bin/env python3
"""Check and update the Yocto Wrynose pins used by kas configurations."""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BASE_FILE = ROOT / "kas" / "base.yml"
CHECK_LAYER_FILE = ROOT / "kas" / "check-layer.yml"
TAG_RE = re.compile(r"^yocto-(?P<series>\d+\.\d+)\.(?P<point>\d+)$")
SHA_RE = re.compile(r"^[0-9a-f]{40}$")


class UpdateCheckError(RuntimeError):
    """An upstream response could not be used safely."""


def _repo_block(text: str, repo: str) -> tuple[int, int]:
    match = re.search(rf"^  {re.escape(repo)}:\s*$", text, re.MULTILINE)
    if not match:
        raise UpdateCheckError(f"repository {repo!r} is missing")
    start = match.start()
    next_repo = re.search(r"^  [^ \n][^:]*:\s*$", text[match.end() :], re.MULTILINE)
    end = match.end() + next_repo.start() if next_repo else len(text)
    return start, end


def parse_kas_pins(path: Path) -> dict[str, dict[str, str]]:
    """Read repository pins without requiring a YAML parser."""
    text = path.read_text()
    pins: dict[str, dict[str, str]] = {}
    for repo in ("bitbake", "openembedded-core", "meta-openembedded", "meta-rauc"):
        start, end = _repo_block(text, repo)
        block = text[start:end]
        entry: dict[str, str] = {}
        for key in ("url", "tag", "branch", "commit"):
            match = re.search(rf"^    {key}:\s*(\S+)(?:\s+#.*)?\s*$", block, re.MULTILINE)
            if match:
                entry[key] = match.group(1).strip("'\"")
        if "commit" not in entry:
            raise UpdateCheckError(f"repository {repo!r} has no commit pin")
        pins[repo] = entry
    return pins


def _git_ls_remote(url: str, ref_type: str) -> str:
    result = subprocess.run(
        ["git", "ls-remote", "--tags" if ref_type == "tags" else "--heads", url],
        check=False,
        capture_output=True,
        text=True,
    )
    if result.returncode:
        raise UpdateCheckError(f"git ls-remote failed for {url}: {result.stderr.strip()}")
    return result.stdout


def parse_tag_refs(output: str, series: str) -> dict[str, str]:
    """Return dereferenced commits for tags in a Yocto series."""
    refs: dict[str, str] = {}
    pending: dict[str, str] = {}
    prefix = f"yocto-{series}."
    for line in output.splitlines():
        fields = line.split()
        if len(fields) != 2 or not SHA_RE.fullmatch(fields[0]):
            continue
        ref = fields[1].removeprefix("refs/tags/")
        if ref.endswith("^{}"):
            name = ref[:-3]
            if name.startswith(prefix):
                refs[name] = fields[0]
        elif ref.startswith(prefix) and TAG_RE.fullmatch(ref):
            pending[ref] = fields[0]
    for name, sha in pending.items():
        refs.setdefault(name, sha)
    return refs


def latest_common_tag(oe_output: str, bitbake_output: str, series: str) -> tuple[str, str, str]:
    oe = parse_tag_refs(oe_output, series)
    bitbake = parse_tag_refs(bitbake_output, series)
    if not oe or not bitbake:
        raise UpdateCheckError(f"no yocto-{series}.* tag exists in both repositories")
    latest_oe = max(oe, key=lambda tag: int(TAG_RE.fullmatch(tag).group("point")))
    latest_bitbake = max(bitbake, key=lambda tag: int(TAG_RE.fullmatch(tag).group("point")))
    if latest_oe != latest_bitbake:
        raise UpdateCheckError(f"latest Yocto tags differ: {latest_oe} versus {latest_bitbake}")
    latest = latest_oe
    return latest, oe[latest], bitbake[latest]


def parse_branch_head(output: str, branch: str) -> str:
    for line in output.splitlines():
        fields = line.split()
        if len(fields) == 2 and fields[1] == f"refs/heads/{branch}" and SHA_RE.fullmatch(fields[0]):
            return fields[0]
    raise UpdateCheckError(f"branch {branch!r} was not found")


def _replace_pin(text: str, repo: str, key: str, value: str) -> str:
    start, end = _repo_block(text, repo)
    block = text[start:end]
    pattern = re.compile(rf"^(    {key}:\s*)\S+(\s*(?:#.*)?)$", re.MULTILINE)
    replaced, count = pattern.subn(rf"\g<1>{value}\g<2>", block, count=1)
    if not count:
        raise UpdateCheckError(f"repository {repo!r} has no {key} pin")
    return text[:start] + replaced + text[end:]


def update_kas_file(path: Path, updates: dict[str, dict[str, str]]) -> None:
    text = path.read_text()
    for repo, values in updates.items():
        for key, value in values.items():
            text = _replace_pin(text, repo, key, value)
    path.write_text(text)


def check(path: Path = BASE_FILE) -> dict[str, object]:
    pins = parse_kas_pins(path)
    current_tag = pins["openembedded-core"].get("tag") or pins["bitbake"].get("tag")
    if not current_tag:
        raise UpdateCheckError("OE-Core has no tag pin")
    if pins["bitbake"].get("tag") != pins["openembedded-core"].get("tag"):
        raise UpdateCheckError("bitbake and openembedded-core have different pinned tags")
    match = TAG_RE.fullmatch(current_tag)
    if not match:
        raise UpdateCheckError(f"unsupported Yocto tag {current_tag!r}")
    series = match.group("series")
    oe_output = _git_ls_remote(pins["openembedded-core"]["url"], "tags")
    bitbake_output = _git_ls_remote(pins["bitbake"]["url"], "tags")
    latest_tag, oe_commit, bitbake_commit = latest_common_tag(oe_output, bitbake_output, series)
    branch_updates: dict[str, str] = {}
    for repo in ("meta-openembedded", "meta-rauc"):
        branch_updates[repo] = parse_branch_head(
            _git_ls_remote(pins[repo]["url"], "heads"), pins[repo].get("branch", "wrynose")
        )
    updates = {
        "bitbake": {"tag": latest_tag, "commit": bitbake_commit},
        "openembedded-core": {"tag": latest_tag, "commit": oe_commit},
        "meta-openembedded": {"commit": branch_updates["meta-openembedded"]},
        "meta-rauc": {"commit": branch_updates["meta-rauc"]},
    }
    changed = any(pins[repo].get(key) != value for repo, values in updates.items() for key, value in values.items())
    return {"pins": pins, "series": series, "latest_tag": latest_tag, "updates": updates, "update": changed}


COMPARE_URLS = {
    "bitbake": "https://github.com/openembedded/bitbake/compare",
    "openembedded-core": "https://github.com/openembedded/openembedded-core/compare",
    "meta-openembedded": "https://github.com/openembedded/meta-openembedded/compare",
    "meta-rauc": "https://github.com/rauc/meta-rauc/compare",
}
RELEASE_NOTES_URL = "https://docs.yoctoproject.org/migration-guides/release-notes-{version}.html"


def changelog_links(result: dict[str, object]) -> list[str]:
    """Link the upstream changes for every repository whose pin moves."""
    pins = result["pins"]
    updates = result["updates"]
    links: list[str] = []
    for repo in ("bitbake", "openembedded-core"):
        current_tag = pins[repo].get("tag", "")
        latest_tag = updates[repo]["tag"]
        if current_tag != latest_tag:
            version = latest_tag.removeprefix("yocto-")
            links.append(f"- `{repo}` release notes: {RELEASE_NOTES_URL.format(version=version)}")
            links.append(
                f"- `{repo}` changes: {COMPARE_URLS[repo]}/{current_tag}...{latest_tag}"
            )
    for repo in ("meta-openembedded", "meta-rauc"):
        current = pins[repo]["commit"]
        latest = updates[repo]["commit"]
        if current != latest:
            links.append(f"- `{repo}` changes: {COMPARE_URLS[repo]}/{current}...{latest}")
    return links


def _write_outputs(result: dict[str, object]) -> str:
    pins = result["pins"]
    updates = result["updates"]
    lines = ["## Yocto Wrynose updates", "", "| Repository | Pin | Current | Latest |", "| --- | --- | --- | --- |"]
    for repo, values in updates.items():
        for key, latest in values.items():
            lines.append(f"| `{repo}` | `{key}` | `{pins[repo].get(key, '')}` | `{latest}` |")
    links = changelog_links(result)
    if links:
        lines += ["", "Upstream changes:", ""] + links
    summary = "\n".join(lines) + "\n"
    output_file = os.environ.get("GITHUB_OUTPUT")
    if output_file:
        with open(output_file, "a", encoding="utf-8") as stream:
            stream.write(f"update={'true' if result['update'] else 'false'}\n")
            stream.write(f"latest_tag={result['latest_tag']}\n")
            stream.write("summary<<EOF\n" + summary + "EOF\n")
    summary_file = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_file:
        Path(summary_file).write_text(summary)
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="check upstream pins")
    parser.add_argument("--update", action="store_true", help="update kas files in place")
    args = parser.parse_args(argv)
    if args.check == args.update:
        parser.error("choose exactly one of --check or --update")
    try:
        result = check()
        summary = _write_outputs(result)
        print(f"update={'true' if result['update'] else 'false'}")
        print(f"latest_tag={result['latest_tag']}")
        print(summary, end="")
        if args.update and result["update"]:
            update_kas_file(BASE_FILE, result["updates"])
            update_kas_file(CHECK_LAYER_FILE, result["updates"])
            print("Updated kas/base.yml and kas/check-layer.yml")
        return 0
    except (OSError, UpdateCheckError, subprocess.SubprocessError) as exc:
        print(f"check-yocto-updates: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
