"""Build one contiguous verity v1 slot. Boot metadata stays outside the slot."""
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

BLOCK = 4096


def protect(image, metadata, capacity):
    """Append tree and RS(255,253) parity, with no random verity superblock."""
    image = Path(image)
    size = image.stat().st_size
    if not 0 < size <= capacity:
        raise ValueError(f"invalid root image size {size} for {capacity}-byte slot")
    blocks = (size + BLOCK - 1) // BLOCK
    level, hashes = blocks, 0
    while level > 1:
        level = (level + 127) // 128
        hashes += level
    parity = 2 * ((blocks + hashes + 252) // 253)
    total = (blocks + hashes + parity) * BLOCK
    if total > capacity:
        raise ValueError(f"protected root needs {total} bytes, slot holds {capacity}")
    with image.open("r+b") as f:
        f.truncate(blocks * BLOCK)
    with tempfile.TemporaryDirectory(dir=image.parent) as tmp:
        tree, fec = Path(tmp) / "tree", Path(tmp) / "fec"
        options = ["--no-superblock", "--hash=sha256", "--salt=-",
                   "--data-block-size=4096", "--hash-block-size=4096"]
        result = subprocess.check_output(
            ["veritysetup", "format", str(image), str(tree), *options,
             "--fec-device", str(fec), "--fec-roots=2"],
            env={**os.environ, "LC_ALL": "C"}, text=True)
        match = re.search(r"^Root hash:[ \t]*([0-9a-f]{64})$", result, re.M)
        if not match:
            raise ValueError("veritysetup did not report a SHA-256 root hash")
        digest = match[1]
        if tree.stat().st_size != hashes * BLOCK or fec.stat().st_size != parity * BLOCK:
            raise ValueError("unexpected verity hash tree or FEC size")
        with image.open("ab") as dest:
            for path in (tree, fec):
                with path.open("rb") as source:
                    shutil.copyfileobj(source, dest)
        # Check the assembled offsets, not just the temporary files.
        subprocess.run(["veritysetup", "verify", str(image), str(image), digest,
                        *options, "--data-blocks", str(blocks),
                        "--hash-offset", str(blocks * BLOCK)], check=True)
        Path(metadata).write_text(f"v1 {blocks} {digest}\n", encoding="ascii")


def bind_dtb(dtb, metadata):
    """The Pro carrier and bundle share a kernel DTB, but have distinct roots."""
    value = Path(metadata).read_text(encoding="ascii").strip()
    if not re.fullmatch(r"v1 [1-9][0-9]{0,5} [0-9a-f]{64}", value):
        raise ValueError("invalid root verity descriptor")
    subprocess.run(["fdtput", "-t", "s", str(dtb), "/", "onekvm,root-verity", value],
                   check=True)
