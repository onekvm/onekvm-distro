"""Decode the current QEMU run's H.264 samples on the build host."""

import os
from pathlib import Path
import shutil
import subprocess
import sys


def results_root():
    """Map the kas /work mount back to the host, including linked worktrees."""
    root = os.getenv("ONEKVM_TEST_RESULTS_DIR") or "/work/test-results"
    if not root.startswith("/work/"):
        return Path(root)
    work = os.getenv("KAS_WORK_DIR")
    if not work:
        repo = Path(__file__).resolve().parents[2]
        if (repo / ".git").is_file():
            common = subprocess.check_output(
                ["git", "-C", repo, "rev-parse", "--path-format=absolute", "--git-common-dir"],
                text=True,
            )
            main = Path(common.strip()).parent
            if (main / ".oe").is_dir():
                repo = main
        work = repo / ".oe"
    return Path(work) / root.removeprefix("/work/")


def decode(path):
    # framecrc with the rawvideo encoder emits one row per decoded picture.
    # Passthrough timestamps prevent output frame-rate conversion from hiding
    # missing pictures. Treat decoder errors as failures even after output.
    result = subprocess.run(
        ["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-err_detect", "explode",
         "-threads", "1", "-f", "h264", "-i", str(path), "-map", "0:v:0",
         "-vsync", "0", "-c:v", "rawvideo", "-f", "framecrc", "-"],
        stdout=subprocess.PIPE, text=True, check=True, timeout=30,
    )
    count = sum(row.startswith("0,") for row in result.stdout.splitlines())
    if count < 5:
        raise RuntimeError(f"{path.name}: decoded {count} pictures, expected at least 5")
    return count


def check(directory):
    with (directory / "summary.txt").open("a") as summary:
        if not shutil.which("ffmpeg"):
            message = "H.264 decoding SKIP (ffmpeg unavailable on host)"
        else:
            counts = []
            for name in ("rtsp", "rtsp-peer", "rustdesk", "rustdesk-peer", "rustdesk-mixed"):
                sample = directory / f"{name}.h264"
                try:
                    expected = int(sample.with_suffix(".frames").read_text())
                    count = decode(sample)
                    if count != expected:
                        raise RuntimeError(
                            f"{sample.name}: decoded {count} pictures for {expected} access units"
                        )
                except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
                    print(f"H.264 decoding FAIL {sample.name} ({type(error).__name__})", file=summary)
                    raise
                counts.append(f"{name}={count}")
            message = "H.264 decoded pictures: " + " ".join(counts)
        print(message)
        print(message, file=summary)


if __name__ == "__main__":
    check(results_root() / f"oe-x86-video-{sys.argv[1]}")
