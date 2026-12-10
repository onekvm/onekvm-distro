"""Remove caches of missing debug source directories under the kas build lock."""

import hashlib
import os
from pathlib import Path
import re
import shutil
import sys
import uuid


def source_missing(source):
    try:
        source.stat()
    except (FileNotFoundError, NotADirectoryError):
        return True
    return False


def legacy_prefix(state):
    source = os.environ.get("LEGACY_DEBUG_SOURCE", "")
    repo = os.environ.get("LEGACY_DEBUG_REPO", "")
    head = os.environ.get("LEGACY_DEBUG_HEAD", "")
    if not (source or repo or head):
        return None
    if not (Path(source).is_absolute() and re.fullmatch(r"[\w.-]+", repo, re.ASCII)
            and re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}|-", head)):
        sys.exit("set LEGACY_DEBUG_SOURCE (former absolute path), LEGACY_DEBUG_REPO and "
                 "LEGACY_DEBUG_HEAD (full commit or '-' for non-Git sources)")
    if not source_missing(Path(source)):
        sys.exit(f"legacy debug source still exists: {source}")
    old_key = "\n".join((state, repo, source, "" if head == "-" else head, ""))
    return hashlib.sha256(os.fsencode(old_key)).hexdigest()[:24]


def prune(build, state):
    build = Path(build).resolve()
    work = build / "tmp/work"
    legacy = legacy_prefix(state)
    for cache in work.glob("*/*/*/onekvm-debug-build/*/*"):
        if not cache.is_dir() or cache.resolve() != cache:
            continue
        if re.fullmatch(r"[0-9a-f]{24}", cache.name):
            marker = cache / ".onekvm-debug-source"
            if not marker.is_file() or marker.is_symlink():
                continue
            source = marker.read_bytes().removesuffix(b"\n")
            if hashlib.sha256(source).hexdigest()[:24] != cache.name:
                continue
            path = Path(os.fsdecode(source))
            if not path.is_absolute() or not source_missing(path):
                continue
            stamp = build / ".onekvm-pruned-debug-builds" / cache.name
            stamp.parent.mkdir(exist_ok=True)
            stamp.write_text(uuid.uuid4().hex)
        elif not legacy or not re.fullmatch(legacy + r"-[0-9]{14}", cache.name):
            continue
        shutil.rmtree(cache)
        print(f"removed {cache}")


if __name__ == "__main__":
    prune(*sys.argv[1:])
