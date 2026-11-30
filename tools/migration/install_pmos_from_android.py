#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Fallback route: install the project's postmarketOS pair from stock recovery.

This is phase 1 of "Android -> postmarketOS -> Mobian".  It uses the same
reviewed recovery chunk transfer as the Mobian installer, but writes the pmOS
boot image to `boot` and the 3 GiB pmOS rootfs to `system`.  Userdata is not
touched; the Android boot partition is backed up before writing.

Phase 2 (from the running pmOS): `tools/migration/install_mobian.py root`,
then `boot`.

Requirements for --write:
    --system-backup  a full raw copy of the stock Android system partition
                     (3,221,225,472 bytes) for rollback
    --accept-data-loss
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import time
from pathlib import Path

from android_boot_image import unpack
from recovery_transfer import BY_NAME, read_block, run, shell, transfer

REPO = Path(__file__).resolve().parents[2]
DEFAULT_ADB = os.environ.get("M10_ADB", "adb")
BY_NAME_BOOT = BY_NAME + "boot"
BY_NAME_SYSTEM = BY_NAME + "system"
BOOT_START, BOOT_SECTORS = 122880, 65536
SYSTEM_START, SYSTEM_SECTORS = 811008, 6291456
SYSTEM_BYTES = SYSTEM_SECTORS * 512


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def adb_state(adb: str) -> str:
    return run(adb, ["get-state"], timeout=10).decode().strip()


def rooted(adb: str) -> None:
    state = adb_state(adb)
    if state != "recovery":
        raise SystemExit(f"adb is in {state!r}; boot the original recovery first")
    compatible = shell(adb, "cat /proc/device-tree/compatible").decode(errors="replace")
    if "rk3399-m10" not in compatible:
        raise SystemExit("this is not an Eben M10")
    status = shell(adb, "cat /proc/self/status").decode(errors="replace")
    if "Uid:\t0\t0\t0\t0" not in status:
        subprocess.run([adb, "root"], check=True, timeout=20)
        for _ in range(40):
            time.sleep(1)
            try:
                if adb_state(adb) == "recovery":
                    break
            except subprocess.CalledProcessError:
                continue
        else:
            raise SystemExit("recovery ADB did not come back after 'adb root'")
    if adb_state(adb) != "recovery":
        raise SystemExit("lost recovery ADB after 'adb root'")


def check_layout(adb: str) -> None:
    resolved_paths = []
    for path, start, sectors in (
            (BY_NAME_BOOT, BOOT_START, BOOT_SECTORS),
            (BY_NAME_SYSTEM, SYSTEM_START, SYSTEM_SECTORS)):
        resolved = shell(adb, f"/tmp/busybox readlink -f {path}").decode().strip()
        resolved_paths.append((path, resolved))
        block = resolved.rsplit("/", 1)[-1]
        actual = shell(adb, f"/tmp/busybox cat /sys/class/block/{block}/start "
                            f"/sys/class/block/{block}/size").decode().split()
        if actual != [str(start), str(sectors)]:
            raise SystemExit(f"{path}: unexpected layout {actual}")
    mounts = shell(adb, "/tmp/busybox cat /proc/mounts").decode(errors="replace")
    for path, resolved in resolved_paths:
        if any(line.split()[0] in (path, resolved) for line in mounts.splitlines()):
            raise SystemExit(f"{path} is mounted; reboot recovery")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--boot", type=Path, required=True)
    parser.add_argument("--system", type=Path, required=True)
    parser.add_argument("--system-backup", type=Path)
    parser.add_argument("--backup-dir", type=Path,
                        default=Path(os.environ.get("M10_BACKUP_DIR", REPO / "dist/stock-backup")))
    parser.add_argument("--adb", default=DEFAULT_ADB)
    parser.add_argument("--busybox", type=Path, default=REPO / "initramfs/busybox")
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--accept-data-loss", action="store_true")
    parser.add_argument("--no-reboot", action="store_true")
    args = parser.parse_args()

    boot = args.boot.expanduser().resolve()
    system = args.system.expanduser().resolve()
    for path in (boot, system):
        if not path.is_file():
            raise SystemExit(f"missing image: {path}")
    if boot.stat().st_size % 4096 or boot.stat().st_size > BOOT_SECTORS * 512:
        raise SystemExit("pmOS boot image is not aligned or exceeds the boot partition")
    if system.stat().st_size % 4096 or system.stat().st_size > SYSTEM_BYTES:
        raise SystemExit("pmOS system image is not aligned or exceeds the system partition")
    payloads = unpack(boot.read_bytes())
    if payloads[2][:4] != b"RSCE":
        raise SystemExit("pmOS boot image has no Rockchip resource payload")
    if args.write:
        if not args.accept_data_loss:
            raise SystemExit("--write replaces Android system; pass --accept-data-loss")
        if not args.system_backup:
            raise SystemExit("--system-backup (full stock system.img) is required for rollback")
        if args.system_backup.stat().st_size != SYSTEM_BYTES:
            raise SystemExit("system backup is not a full 3 GiB raw system partition image")

    print(f"boot   {boot.name} {boot.stat().st_size} bytes")
    print(f"system {system.name} {system.stat().st_size} bytes")

    rooted(args.adb)
    subprocess.run([args.adb, "push", str(args.busybox), "/tmp/busybox"],
                   check=True, capture_output=True)
    shell(args.adb, "/tmp/busybox chmod 755 /tmp/busybox")
    if b"uid=0" not in shell(args.adb, "/tmp/busybox id"):
        raise SystemExit("root recovery ADB is required")
    if b"M10_ORIGINAL_RECOVERY" not in shell(
            args.adb, "/tmp/busybox test -x /sbin/recovery && echo M10_ORIGINAL_RECOVERY"):
        raise SystemExit("original recovery executable missing")
    check_layout(args.adb)

    backup_dir = args.backup_dir.expanduser().resolve()
    backup_dir.mkdir(parents=True, exist_ok=True)
    backup = backup_dir / "boot-before-pmos.img"
    print("backing up the current boot partition ...", flush=True)
    current = read_block(args.adb, BY_NAME_BOOT, BOOT_SECTORS * 512)
    backup.write_bytes(current)
    (backup_dir / "boot-before-pmos.json").write_text(json.dumps({
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "partition": BY_NAME_BOOT,
        "sha256": hashlib.sha256(current).hexdigest(),
        "size": len(current),
    }, indent=2) + "\n")
    print(f"boot backup: {backup}")

    if not args.write:
        print("PREFLIGHT_ONLY; add --write --accept-data-loss --system-backup to install pmOS")
        return

    print("writing pmOS system ...", flush=True)
    with system.open("rb") as stream:
        transfer(args.adb, stream, BY_NAME_SYSTEM, system.stat().st_size)
    print("writing pmOS boot ...", flush=True)
    with boot.open("rb") as stream:
        boot_sha = transfer(args.adb, stream, BY_NAME_BOOT, boot.stat().st_size)
    if boot_sha != sha256_file(boot):
        raise SystemExit("pmOS boot readback mismatch")
    shell(args.adb, "/tmp/busybox sync")
    print("PMOS_INSTALL_COMPLETE", flush=True)
    print("Next: boot pmOS, then run tools/migration/install_mobian.py root, then boot.")
    if not args.no_reboot:
        subprocess.run([args.adb, "reboot"], check=True)


if __name__ == "__main__":
    main()
