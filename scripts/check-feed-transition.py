#!/usr/bin/env python3
"""Reject package removals and version downgrades within a feed version."""

import argparse
from pathlib import Path
import sys

from feed_policy import system_image_only, withdrawn_from_feed


def packages(root, parse_version):
    result = {}
    if not root.is_dir():
        return result
    for index in sorted(root.rglob("Packages")):
        if not index.is_file():
            continue
        channel = str(index.parent.relative_to(root))
        for stanza in index.read_text().split("\n\n"):
            fields = {}
            for line in stanza.splitlines():
                if line and not line[0].isspace() and ": " in line:
                    key, value = line.split(": ", 1)
                    fields[key] = value
            if "Package" in fields:
                key = channel, fields["Package"], fields["Architecture"]
                version = fields["Version"]
                # Older indexes may retain several versions of one package.
                # Compare the highest version opkg can select, independent of
                # stanza order, so duplicates cannot hide a downgrade.
                if key not in result or parse_version(version).compare(parse_version(result[key])) > 0:
                    result[key] = version
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("--opkg-lib", type=Path, required=True)
    args = parser.parse_args()
    # Use the same version ordering as the native feed indexer, including epochs
    # and OE revisions; lexical comparison would incorrectly order r9 and r10.
    sys.path.insert(0, str(args.opkg_lib))
    from opkg import parse_version

    before, after = packages(args.before, parse_version), packages(args.after, parse_version)
    errors = []
    for key in sorted(after):
        if system_image_only(key[1]):
            errors.append(f"system-image-only package in extension feed: {'/'.join(key)}; use sqfs")
        if withdrawn_from_feed(key[1]):
            errors.append(f"withdrawn package in extension feed: {'/'.join(key)}")
    for key, version in sorted(before.items()):
        name = "/".join(key)
        if key not in after and (system_image_only(key[1]) or withdrawn_from_feed(key[1])):
            continue  # Explicit policy retirements retain other transition safeguards.
        if key not in after:
            errors.append(f"removed: {name} ({version})")
        elif parse_version(after[key]).compare(parse_version(version)) < 0:
            errors.append(f"downgraded: {name} {version} -> {after[key]}")
    if errors:
        print("feed transition rejected; restore the missing/newer IPKs before publishing:", file=sys.stderr)
        print("\n".join(errors), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
