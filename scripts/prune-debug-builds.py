"""Remove caches of missing debug source directories under the kas build lock."""

import argparse
import hashlib
import os
from pathlib import Path
import re
import shutil
import sys
import uuid


def source_status(source, parent_id):
    if not source.name:
        return "exists"
    try:
        parent = os.open(source.parent, os.O_RDONLY | os.O_DIRECTORY)
    except OSError:
        return "unavailable"
    try:
        # Verify the parent and check its entry through the same descriptor.
        info = os.fstat(parent)
        try:
            os.stat(source.name, dir_fd=parent, follow_symlinks=False)
        except FileNotFoundError:
            return "missing" if parent_id == f"{info.st_dev}:{info.st_ino}" else "unavailable"
    except OSError:
        return "unavailable"
    finally:
        os.close(parent)
    return "exists"


def legacy_prefix(state):
    source = os.environ.get("LEGACY_DEBUG_SOURCE", "")
    repo = os.environ.get("LEGACY_DEBUG_REPO", "")
    head = os.environ.get("LEGACY_DEBUG_HEAD", "")
    parent_id = os.environ.get("LEGACY_DEBUG_PARENT_ID", "")
    if not (source or repo or head):
        return None
    if not (Path(source).is_absolute() and re.fullmatch(r"[\w.-]+", repo, re.ASCII)
            and re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}|-", head)):
        sys.exit("set LEGACY_DEBUG_SOURCE (former absolute path), LEGACY_DEBUG_REPO and "
                 "LEGACY_DEBUG_HEAD (full commit or '-' for non-Git sources)")
    status = source_status(Path(source), parent_id)
    if status == "exists":
        sys.exit(f"legacy debug source still exists: {source}")
    if status == "unavailable":
        print(f"skipped legacy source {source}: original parent directory could not be verified",
              file=sys.stderr)
        return None
    old_key = "\n".join((state, repo, source, "" if head == "-" else head, ""))
    return hashlib.sha256(os.fsencode(old_key)).hexdigest()[:24]


def prune(build, state, dry_run):
    build = Path(build).resolve()
    work = build / "tmp/work"
    legacy = legacy_prefix(state)
    for cache in work.glob("*/*/*/onekvm-debug-build/*/*"):
        if not cache.is_dir() or cache.resolve() != cache:
            continue
        current_format = re.fullmatch(r"[0-9a-f]{24}", cache.name)
        if current_format:
            marker = cache / ".onekvm-debug-source"
            if not marker.is_file() or marker.is_symlink():
                continue
            source, _, parent_id = marker.read_bytes().partition(b"\n")
            if hashlib.sha256(source).hexdigest()[:24] != cache.name:
                continue
            path = Path(os.fsdecode(source))
            if not path.is_absolute():
                continue
            status = source_status(path, os.fsdecode(parent_id).removesuffix("\n"))
            if status == "unavailable":
                print(f"skipped {cache}: original parent directory could not be verified for {path}",
                      file=sys.stderr)
            if status != "missing":
                continue
        elif not legacy or not re.fullmatch(legacy + r"-[0-9]{14}", cache.name):
            continue
        if dry_run:
            print(f"would remove {cache}")
            continue
        if current_format:
            stamp = build / ".onekvm-pruned-debug-builds" / cache.name
            stamp.parent.mkdir(exist_ok=True)
            stamp.write_text(uuid.uuid4().hex)
        shutil.rmtree(cache)
        print(f"removed {cache}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build")
    parser.add_argument("state")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    prune(args.build, args.state, args.dry_run)
