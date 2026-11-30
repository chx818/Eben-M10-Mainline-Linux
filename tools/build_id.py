#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Single build-ID definition shared by boot and rootfs images.

The initramfs refuses to boot a rootfs whose `/etc/eben-m10-build-id` differs
from the ID embedded in the boot ramdisk.  Both builders must therefore hash
exactly the same inputs.  Anything that changes the board kernel, DTB, overlay,
guard or initramfs must change this ID.
"""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path

from m10_common import KERNEL_OUT, REPO, find_busybox, sha256_file


def tree_hash(root: Path) -> str:
    digest = hashlib.sha256()
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        digest.update(str(path.relative_to(root)).encode())
        digest.update(b"\0")
        digest.update(path.read_bytes())
    return digest.hexdigest()


def compute_build_id(image: Path | None = None, dtb: Path | None = None) -> str:
    image = (image or KERNEL_OUT / "arch/arm64/boot/Image").expanduser().resolve()
    dtb = (dtb or KERNEL_OUT / "arch/arm64/boot/dts/rockchip/rk3399-m10-mobian-gps.dtb"
           ).expanduser().resolve()
    inputs = [
        ("overlay", tree_hash(REPO / "overlay")),
        ("image", sha256_file(image)),
        ("dtb", sha256_file(dtb)),
        # Hash the sources, not the rebuilt binaries: a rebuild must not change
        # the boot/rootfs pairing ID when the inputs are unchanged.
        ("guard-source", sha256_file(REPO / "kernel/m10-mobian-boot-guard.c")),
        ("gps-power-source", sha256_file(REPO / "kernel/m10-gps-power.c")),
        ("initramfs-init", sha256_file(REPO / "initramfs/init")),
        ("busybox", sha256_file(find_busybox())),
    ]
    digest = hashlib.sha256()
    for name, value in inputs:
        digest.update(name.encode())
        digest.update(b"\0")
        digest.update(value.encode())
        digest.update(b"\0")
    return digest.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", type=Path)
    parser.add_argument("--dtb", type=Path)
    args = parser.parse_args()
    print(compute_build_id(args.image, args.dtb))


if __name__ == "__main__":
    main()
