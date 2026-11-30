# SPDX-License-Identifier: MIT
"""Shared paths and small helpers for the Eben M10 release tree.

All scripts in this repository resolve paths through this module.  Nothing is
hard-wired to a developer machine: override the environment variables below
when the default layout does not fit.

    M10_BUILD_DIR   scratch/build directory (default: ~/m10-build)
    M10_KERNEL_SRC  kernel source tree (default: $M10_BUILD_DIR/linux-7.3.6)
    M10_KERNEL_OUT  kernel output directory (default: $M10_BUILD_DIR/kernel-out)
    M10_DIST        release output directory (default: <repo>/dist)
    M10_DOWNLOADS   downloaded source images (default: $M10_BUILD_DIR/downloads)
    M10_CROSS_COMPILE  cross prefix (default: aarch64-linux-gnu-)
    M10_JOBS        parallel build jobs
    M10_HOST        device SSH host (default: 172.16.42.1)
    M10_USER        device SSH user (default: m10)
    M10_PASSWORD    device SSH/sudo password (required by install tools)
"""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]


def _path(env_name: str, default: Path) -> Path:
    value = os.environ.get(env_name)
    return Path(value).expanduser().resolve() if value else default.resolve()


BUILD = _path("M10_BUILD_DIR", Path.home() / "m10-build")
KERNEL_SRC = _path("M10_KERNEL_SRC", BUILD / "linux-7.3.6")
KERNEL_OUT = _path("M10_KERNEL_OUT", BUILD / "kernel-out")
DIST = _path("M10_DIST", REPO / "dist")
DOWNLOADS = _path("M10_DOWNLOADS", BUILD / "downloads")
CROSS_COMPILE = os.environ.get("M10_CROSS_COMPILE", "aarch64-linux-gnu-")
JOBS = os.environ.get("M10_JOBS", str(os.cpu_count() or 4))

KERNEL_VERSION = "7.3.6"
KERNEL_RELEASE = "7.3.6-m10"
KERNEL_TARBALL = f"linux-{KERNEL_VERSION}.tar.xz"
KERNEL_URL = f"https://cdn.kernel.org/pub/linux/kernel/v7.x/{KERNEL_TARBALL}"
KERNEL_SHA256 = "8183d475a76a0faffa92d6cd500af421f589dfd0300a0f1060bb875e11d45723"

MOBIAN_IMAGE = "mobian-rockchip-phosh-13.0.img.xz"
MOBIAN_URL = "https://images.mobian.org/rockchip/" + MOBIAN_IMAGE
MOBIAN_SHA256 = "a5bcca00e326dfd8bef09b3bd6b03dc283d1293c898db69c9b44747cdd5ed47c"
MOBIAN_IMAGE_BYTES = 1026326552
MOBIAN_PARTITION_BYTES = 10670141 * 512


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def run(command, **kwargs):
    print("+", " ".join(str(part) for part in command), flush=True)
    kwargs.setdefault("check", True)
    return subprocess.run(command, **kwargs)


def require_root() -> None:
    if os.geteuid() != 0:
        raise SystemExit("Run as root (use sudo -E so M10_* variables are preserved).")


def cross_tool(name: str) -> str:
    return CROSS_COMPILE + name


def ensure_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path


def device_credentials() -> tuple[str, str]:
    user = os.environ.get("M10_USER", "m10")
    password = os.environ.get("M10_PASSWORD")
    if not password:
        raise SystemExit(
            "Set M10_PASSWORD (and optionally M10_USER / M10_HOST) before using "
            "device tools. Credentials are never read from repository files."
        )
    return user, password


def device_host() -> str:
    return os.environ.get("M10_HOST", "172.16.42.1")


def find_busybox() -> Path:
    """Locate a static busybox for the initramfs.

    The repository ships one under initramfs/busybox (Alpine busybox, GPL-2.0).
    M10_BUSYBOX overrides it.  The file must be an aarch64 ELF; the mode bits
    are normalized by the initramfs builder because Windows/DrvFS often reports
    them as non-executable.
    """
    candidates = []
    if os.environ.get("M10_BUSYBOX"):
        candidates.append(Path(os.environ["M10_BUSYBOX"]).expanduser())
    candidates.append(REPO / "initramfs" / "busybox")
    found = shutil.which("busybox")
    if found:
        candidates.append(Path(found))
    for candidate in candidates:
        if not candidate.is_file():
            continue
        header = candidate.read_bytes()[:20]
        if header[:4] != b"\x7fELF" or header[18:20] != b"\xb7\x00":
            continue
        return candidate.resolve()
    raise SystemExit(
        "No busybox found. Place a static aarch64 busybox at initramfs/busybox "
        "or set M10_BUSYBOX=/path/to/busybox."
    )


def print_env() -> None:
    print(f"repo        {REPO}")
    print(f"build       {BUILD}")
    print(f"kernel src  {KERNEL_SRC}")
    print(f"kernel out  {KERNEL_OUT}")
    print(f"dist        {DIST}")
    print(f"downloads   {DOWNLOADS}")
    print(f"cross       {CROSS_COMPILE}")
    print(f"jobs        {JOBS}")


if __name__ == "__main__":
    print_env()
