#!/usr/bin/env python3
"""Stage a Core preview asset and record its tag and checksum.

Usage: core-release-record.py <release dir> <archive name> <inc file> <UTC timestamp> [--downloads DIR]

The archive name is ONEKVM_CORE_BIN_NAME without .tar.xz. Entries for other
Core versions are dropped: the prebuilt recipe only fetches its own version.
"""

import argparse
import copy
import fcntl
import hashlib
import io
import json
import os
import re
import shutil
import sys
import tarfile
import tempfile
from datetime import datetime
from pathlib import Path

ENTRY = re.compile(
    r'^ONEKVM_CORE_BIN_(SHA256|PREVIEW_TAG|PREVIEW_ASSET|PREVIEW_ROOT)'
    r'\[([^\]]+)\] = "([^"\n]+)"$'
)
NAME = re.compile(
    r'^onekvm-core-(?P<version>(?P<pv>[a-zA-Z0-9.+_-]+)-g[0-9a-f]{12})-'
    r'(?P<machine>[a-zA-Z0-9_-]+)-(?:standard|pro)$'
)


def sha256(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def record(inc, name, version, tag, asset, checksum):
    header = []
    entries = {}
    started = False
    for line in inc.read_text().splitlines():
        entry = ENTRY.match(line)
        if entry is None:
            if started:
                sys.exit('%s: unexpected line after the entries: %s' % (inc, line))
            header.append(line)
            continue
        started = True
        field, other_name, value = entry.groups()
        other = NAME.fullmatch(other_name)
        if other and other.group('version') == version:
            entries[other_name, field] = value
    entries[name, 'SHA256'] = checksum
    entries[name, 'PREVIEW_TAG'] = tag
    entries[name, 'PREVIEW_ASSET'] = asset
    entries[name, 'PREVIEW_ROOT'] = asset
    lines = header + [f'ONEKVM_CORE_BIN_{field}[{archive}] = "{value}"'
                      for (archive, field), value in sorted(entries.items())]
    partial = inc.with_suffix('.inc.tmp')
    partial.write_text('\n'.join(lines) + '\n')
    shutil.copymode(inc, partial)
    partial.replace(inc)


def release_platform(manifest):
    arch, abi = manifest['target'].split('-linux-', 1)
    arch = arch.removesuffix('-unknown')
    tune = manifest['tune_features'].split()
    if arch == 'aarch64' or arch.startswith('arm'):
        cpu = next((feature for feature in tune if feature.startswith('cortex')), None)
        if cpu:
            arch += '-' + cpu
    elif arch == 'x86_64':
        level = next((feature for feature in tune if feature.startswith('x86-64-v')), None)
        if level:
            arch += '-' + level.removeprefix('x86-64-')
    return f'{arch}-{abi}'


def pack_public_archive(source, name, asset, platform, manifest, destination):
    manifest = {key: value for key, value in manifest.items() if key not in ('machine', 'edition')}
    manifest.update(name=asset, schema=2)
    with tarfile.open(destination, 'w:xz', format=tarfile.GNU_FORMAT, preset=9) as target:
        for source_member in source:
            if source_member.name != name and not source_member.name.startswith(name + '/'):
                sys.exit(f'unexpected Core archive member: {source_member.name}')
            if not (source_member.isdir() or source_member.isfile()):
                sys.exit(f'unsupported Core archive member: {source_member.name}')
            member = copy.copy(source_member)
            relative = member.name.removeprefix(name)
            member.name = asset + relative
            if member.isdir():
                target.addfile(member)
                continue
            with source.extractfile(source_member) as contents:
                if relative == '/manifest.json':
                    data = (json.dumps(manifest, indent=2, sort_keys=True) + '\n').encode()
                elif relative == '/THIRD-PARTY-NOTICES.txt':
                    contents.readline()
                    heading = f"OneKVM Core {manifest['version']} for {platform}\n"
                    data = heading.encode() + contents.read()
                else:
                    target.addfile(member, contents)
                    continue
            member.size = len(data)
            target.addfile(member, io.BytesIO(data))


def public_contents(path):
    """Return an archive's members and contents, ignoring executable code."""
    contents = {}
    with tarfile.open(path, 'r:xz') as archive:
        for member in archive:
            data = None
            if member.isfile() and '/bin/' not in member.name:
                with archive.extractfile(member) as stream:
                    data = stream.read()
                if member.name.endswith('/manifest.json'):
                    manifest = json.loads(data)
                    manifest['executables'] = sorted(manifest.get('executables', {}))
                    data = manifest
            contents[member.name] = (member.type, member.mode, data)
    return contents


def main(release_dir, name, inc_file, timestamp, downloads=None):
    match = NAME.fullmatch(name)
    if not match:
        sys.exit(f'not a Core release name: {name}')
    if not re.fullmatch(r'[0-9]{8}T[0-9]{6}Z', timestamp):
        sys.exit('UTC timestamp must use YYYYMMDDTHHMMSSZ')
    try:
        datetime.strptime(timestamp, '%Y%m%dT%H%M%SZ')
    except ValueError:
        sys.exit(f'invalid UTC timestamp: {timestamp}')

    version, pv = match.group('version', 'pv')
    tag = f'onekvm-{pv}-preview-{timestamp}'
    archive = Path(release_dir) / f'{name}.tar.xz'
    checksum_file = archive.with_suffix('.xz.sha256')
    fields = checksum_file.read_text().split()
    checksum = sha256(archive)
    if not fields or fields[0] != checksum:
        sys.exit(f'checksum mismatch: {archive}')

    inc = Path(inc_file)
    # Different machine builds share the record. Lock its directory so the
    # lock survives replacing the file atomically.
    lock = os.open(inc.parent, os.O_RDONLY)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX)
        with tarfile.open(archive, 'r:xz') as source:
            with source.extractfile(f'{name}/manifest.json') as stream:
                manifest = json.load(stream)
            if manifest['name'] != name or manifest['version'] != version:
                sys.exit(f'Core manifest does not match archive name: {archive}')
            platform = release_platform(manifest)
            if not re.fullmatch(r'[a-zA-Z0-9_+-]+', platform):
                sys.exit(f'invalid Core release platform: {platform}')
            asset = archive.parent / tag / f'onekvm-core-{pv}-{platform}.tar.xz'
            asset_name = asset.name.removesuffix('.tar.xz')
            cache = Path(downloads) / f'{asset_name}-{tag}.tar.xz' if downloads else None
            asset.parent.mkdir(exist_ok=True)
            with tempfile.TemporaryDirectory(dir=asset.parent) as temp:
                partial = Path(temp) / asset.name
                pack_public_archive(source, name, asset_name, platform, manifest, partial)
                checksum = sha256(partial)
                # Machines of one platform publish one archive. Builds in other
                # build directories can lay out the same code differently.
                if cache and cache.exists() and sha256(cache) != checksum:
                    if public_contents(cache) != public_contents(partial):
                        sys.exit(f'{cache} holds a different Core build for {platform}')
                    shutil.copyfile(cache, partial)
                    checksum = sha256(partial)
                if asset.exists() and sha256(asset) != checksum:
                    sys.exit(f'preview asset already exists with a different checksum: {asset}')
                partial.replace(asset)
        asset.with_suffix('.xz.sha256').write_text(f'{checksum}  {asset.name}\n')
        if cache:
            partial = cache.with_suffix('.xz.tmp')
            shutil.copyfile(asset, partial)
            partial.replace(cache)
        record(inc, name, version, tag, asset_name, checksum)
    finally:
        os.close(lock)
    print(f'Core preview {tag}: {asset} (sha256 {checksum})')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('release_dir')
    parser.add_argument('name')
    parser.add_argument('inc_file')
    parser.add_argument('timestamp')
    parser.add_argument('--downloads')
    main(**vars(parser.parse_args()))
