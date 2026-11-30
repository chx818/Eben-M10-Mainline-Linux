#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Assemble the M10 Mobian boot image from a built kernel tree.

Inputs:
    $M10_KERNEL_OUT/arch/arm64/boot/Image
    $M10_KERNEL_OUT/arch/arm64/boot/dts/rockchip/rk3399-m10-mobian-gps.dtb
    $M10_BUILD_DIR/bin/{m10-boot-guard,m10-reboot-mode}
    initramfs/init and a static aarch64 busybox
Outputs:
    $M10_DIST/mobian-m10-boot.img
    $M10_DIST/boot-manifest.json
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

from m10_common import (
    BUILD, DIST, KERNEL_OUT, KERNEL_RELEASE, REPO, find_busybox,
)
from android_boot_image import pack, unpack
from rockchip_images import resource
from make_legacy_entry import build as build_legacy_entry
from build_id import compute_build_id

APPLETS = (
    "sh", "mount", "mountpoint", "mkdir", "sleep", "seq", "cat", "grep",
    "blkid", "switch_root", "kill", "rm", "umount",
)


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kernel-out", type=Path, default=KERNEL_OUT)
    parser.add_argument("--dist", type=Path, default=DIST)
    parser.add_argument("--dtb", default="rk3399-m10-mobian-gps.dtb")
    parser.add_argument("--boot-guard", type=Path, default=BUILD / "bin/m10-boot-guard")
    parser.add_argument("--reboot-mode", type=Path, default=BUILD / "bin/m10-reboot-mode")
    parser.add_argument("--initramfs-dir", type=Path, default=REPO / "initramfs")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    kernel_out = args.kernel_out.expanduser().resolve()
    dist = args.dist.expanduser().resolve()
    BUILD.mkdir(parents=True, exist_ok=True)
    image = kernel_out / "arch/arm64/boot/Image"
    dtb = kernel_out / "arch/arm64/boot/dts/rockchip" / args.dtb
    guard = args.boot_guard.expanduser().resolve()
    reboot_mode = args.reboot_mode.expanduser().resolve()
    init = args.initramfs_dir / "init"
    for path in (image, dtb, guard, reboot_mode, init):
        if not path.exists():
            raise SystemExit(f"missing input: {path}")

    busybox = find_busybox()
    legacy = image.with_name("Image.legacy-entry")
    if not legacy.exists() or legacy.stat().st_mtime < image.stat().st_mtime:
        build_legacy_entry(image, legacy, BUILD / "legacy-entry")

    kernel = legacy.read_bytes()
    dtb_data = dtb.read_bytes()
    build_id = compute_build_id(image, dtb)

    with tempfile.TemporaryDirectory(prefix="m10-initramfs-", dir=BUILD) as temp:
        root = Path(temp)
        for name in ("bin", "etc", "dev", "proc", "sys", "run"):
            (root / name).mkdir()
        shutil.copy2(busybox, root / "bin/busybox")
        (root / "bin/busybox").chmod(0o755)
        for applet in APPLETS:
            (root / "bin" / applet).symlink_to("busybox")
        shutil.copy2(init, root / "init")
        (root / "init").chmod(0o755)
        shutil.copy2(guard, root / "bin/m10-boot-guard")
        (root / "bin/m10-boot-guard").chmod(0o755)
        shutil.copy2(reboot_mode, root / "bin/m10-reboot-mode")
        (root / "bin/m10-reboot-mode").chmod(0o755)
        (root / "etc/eben-m10-build-id").write_text(build_id + "\n")
        subprocess.run(["/bin/sh", "-n", str(root / "init")], check=True)
        paths = sorted(str(path.relative_to(root)) for path in root.rglob("*"))
        archive = subprocess.check_output(
            ["cpio", "--null", "-o", "--format=newc", "--owner=0:0"],
            input=("\0".join(paths) + "\0").encode(), cwd=root,
            stderr=subprocess.DEVNULL)
        ramdisk = gzip.compress(archive, compresslevel=9, mtime=0)

    second = resource(dtb_data)
    boot = pack(kernel, ramdisk, second)
    if len(boot) % 4096:
        second += bytes(-len(boot) % 4096)
        boot = pack(kernel, ramdisk, second)
    if len(boot) >= 32 * 1024 * 1024:
        raise SystemExit(f"boot image too large: {len(boot)} bytes")
    if unpack(boot) != [kernel, ramdisk, second]:
        raise SystemExit("boot image round-trip failed")

    dist.mkdir(parents=True, exist_ok=True)
    output = (args.output or dist / "mobian-m10-boot.img").expanduser().resolve()
    output.write_bytes(boot)
    boot_gz = gzip.compress(boot, compresslevel=1, mtime=0)
    output.with_suffix(".img.gz").write_bytes(boot_gz)

    manifest = {
        "distribution": "Mobian 13 Phosh / Eben M10",
        "kernel_release": KERNEL_RELEASE,
        "build_id": build_id,
        "boot_file": output.name,
        "boot_size": len(boot),
        "boot_sha256": sha(boot),
        "boot_gzip_sha256": sha(boot_gz),
        "kernel_sha256": sha(kernel),
        "kernel_image_sha256": sha(image.read_bytes()),
        "dtb": args.dtb,
        "dtb_sha256": sha(dtb_data),
        "ramdisk_sha256": sha(ramdisk),
        "busybox_sha256": sha(busybox.read_bytes()),
        "boot_guard_sha256": sha(guard.read_bytes()),
        "reboot_mode_sha256": sha(reboot_mode.read_bytes()),
        "root_device": "/dev/mmcblk0p15",
        "root_physical_lba": 7144512,
        "root_capacity_bytes": 58879082496,
        "root_label": "mobian_m10",
        "firstboot_watchdog_seconds": 900,
        "firstboot_confirmation_required": True,
        "gps_enabled": True,
        "device_boot_tested": False,
        "notes": "Boot image is packed for the stock Rockchip/Android bootloader. "
                 "Keep the original boot partition backup before flashing.",
    }
    (dist / "boot-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    (dist / "SHA256SUMS.boot").write_text(
        f"{manifest['boot_sha256']}  {output.name}\n"
        f"{manifest['boot_gzip_sha256']}  {output.name}.gz\n")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
