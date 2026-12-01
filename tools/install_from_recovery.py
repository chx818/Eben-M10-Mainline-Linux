#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Install Mobian directly from the stock Android recovery over ADB.

This mirrors the validated Android -> postmarketOS install: boot the original
recovery with volume-up + USB, `adb root`, verify the physical partitions,
then push the image in 8 MiB chunks, write each chunk with `dd`, and read it
back byte-for-byte.  The M10 transfer mechanism itself was validated on this
tablet; applying it to the 8 GiB userdata partition is the same code path but
has not yet been run end-to-end on hardware.

Write order is deliberate: **userdata (rootfs) first, boot last**.  If the
rootfs transfer fails, the Android boot image is untouched and recovery can
retry.  The stock recovery, U-Boot, trust, misc and system partitions are never
written.

Without --write this only runs the preflight and prints the plan.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

from android_boot_image import unpack
from recovery_transfer import BY_NAME, read_block, run, shell, transfer

REPO = Path(__file__).resolve().parents[1]
BY_NAME_BOOT = BY_NAME + "boot"
BY_NAME_USERDATA = BY_NAME + "userdata"
BOOT_START, BOOT_SECTORS = 122880, 65536
USERDATA_START, USERDATA_SECTORS = 7144512, 114998208


def find_adb(explicit: str | None = None) -> str:
    if explicit:
        return explicit
    env_adb = os.environ.get("M10_ADB")
    if env_adb:
        return env_adb
    which = shutil.which("adb")
    if which:
        return which
    names = ("adb.exe", "adb") if os.name == "nt" else ("adb",)
    search_dirs = [
        REPO / "platform-tools",
        REPO / "tools/.cache/platform-tools",
        Path.cwd(),
        Path.cwd() / "platform-tools",
        Path.home() / "Downloads/platform-tools",
    ]
    for directory in search_dirs:
        for name in names:
            candidate = directory / name
            if candidate.is_file():
                return str(candidate)
    return "adb"


def resolve_default_file(filename: str) -> Path:
    for candidate in (
        REPO / "dist" / filename,
        Path.cwd() / filename,
        Path.cwd() / "dist" / filename,
        REPO / filename,
    ):
        if candidate.is_file():
            return candidate
    return REPO / "dist" / filename


def load_sha256sums(*directories: Path) -> dict[str, str]:
    sums: dict[str, str] = {}
    for directory in directories:
        for name in ("SHA256SUMS", "SHA256SUMS.boot", "SHA256SUMS.rootfs"):
            path = directory / name
            if not path.is_file():
                continue
            for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
                parts = line.strip().split()
                if len(parts) >= 2 and len(parts[0]) == 64:
                    sums[Path(parts[1]).name] = parts[0].lower()
    return sums


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def adb_state(adb: str) -> str:
    return run(adb, ["get-state"], timeout=10).decode().strip()


def load_manifest(path: Path | None, *candidates: Path) -> dict:
    merged: dict = {}
    if path:
        return json.loads(path.read_text(encoding="utf-8"))
    for candidate in candidates:
        if candidate.is_file():
            data = json.loads(candidate.read_text(encoding="utf-8"))
            for key, value in data.items():
                merged.setdefault(key, value)
    return merged


def rooted(adb: str) -> None:
    state = adb_state(adb)
    if state != "recovery":
        raise SystemExit(f"adb is in {state!r}; boot the original recovery first "
                         "(power off, hold volume-up, plug USB)")
    compatible = shell(adb, "cat /proc/device-tree/compatible").decode(errors="replace")
    if "rk3399-m10" not in compatible:
        raise SystemExit("this is not an Eben M10 (compatible string mismatch)")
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
    again = adb_state(adb)
    if again != "recovery":
        raise SystemExit(f"lost recovery ADB after 'adb root' ({again!r})")


def check_layout(adb: str) -> None:
    resolved_paths = []
    for path, start, sectors in (
            (BY_NAME_BOOT, BOOT_START, BOOT_SECTORS),
            (BY_NAME_USERDATA, USERDATA_START, USERDATA_SECTORS)):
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
            raise SystemExit(f"{path} is mounted; stop and reboot recovery")
    if any(len(line.split()) > 1 and line.split()[1] == "/data"
           for line in mounts.splitlines()):
        raise SystemExit("recovery has /data mounted; reboot recovery before installing")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--boot", type=Path, default=resolve_default_file("mobian-m10-boot.img"))
    parser.add_argument("--rootfs", type=Path, default=resolve_default_file("mobian-m10-rootfs.img.gz"))
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--rootfs-size", type=int)
    parser.add_argument("--backup-dir", type=Path,
                        default=Path(os.environ.get("M10_BACKUP_DIR", REPO / "dist/stock-backup")))
    parser.add_argument("--adb", default=None)
    parser.add_argument("--busybox", type=Path, default=REPO / "initramfs/busybox")
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--accept-data-loss", action="store_true")
    parser.add_argument("--restore-boot", action="store_true")
    parser.add_argument("--no-reboot", action="store_true")
    args = parser.parse_args()
    adb = find_adb(args.adb)

    boot = args.boot.expanduser().resolve()
    rootfs = args.rootfs.expanduser().resolve()
    if not args.restore_boot:
        if not boot.is_file():
            raise SystemExit(f"missing boot image: {boot}")
        if not rootfs.is_file():
            raise SystemExit(f"missing rootfs image: {rootfs}")
    if not args.busybox.is_file():
        raise SystemExit(f"missing static busybox: {args.busybox}")

    manifest = load_manifest(args.manifest,
                             rootfs.parent / "rootfs-manifest.json",
                             boot.parent / "boot-manifest.json",
                             boot.parent / "install-manifest.json")
    sums = load_sha256sums(rootfs.parent, boot.parent)
    if args.restore_boot:
        backup = args.backup_dir.expanduser().resolve() / "boot-before.img"
        if not backup.is_file():
            raise SystemExit(f"no boot backup at {backup}")
        if backup.stat().st_size != BOOT_SECTORS * 512:
            raise SystemExit("boot backup is not a full 32 MiB partition image")
        metadata_path = backup.with_name("boot-before.json")
        if metadata_path.is_file():
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            if sha256_file(backup) != metadata.get("sha256"):
                raise SystemExit("boot backup SHA-256 does not match boot-before.json")
        rooted(adb)
        subprocess.run([adb, "push", str(args.busybox), "/tmp/busybox"],
                       check=True, capture_output=True)
        shell(adb, "/tmp/busybox chmod 755 /tmp/busybox")
        check_layout(adb)
        if not args.write:
            print("PREFLIGHT_ONLY: --write would restore the stock boot backup")
            return
        print("restoring stock boot; userdata is untouched", flush=True)
        with backup.open("rb") as stream:
            transfer(adb, stream, BY_NAME_BOOT, backup.stat().st_size)
        shell(adb, "/tmp/busybox sync")
        print("STOCK_BOOT_RESTORED", flush=True)
        if not args.no_reboot:
            subprocess.run([adb, "reboot"], check=True)
        return

    boot_size = boot.stat().st_size
    if boot_size % 4096 or boot_size > BOOT_SECTORS * 512:
        raise SystemExit("boot image is not 4096-aligned or exceeds the boot partition")
    boot_sha = sha256_file(boot)
    payloads = unpack(boot.read_bytes())
    if payloads[2][:4] != b"RSCE":
        raise SystemExit("boot image does not contain a Rockchip resource payload")

    if not args.accept_data_loss and args.write:
        raise SystemExit("--write erases userdata; pass --accept-data-loss explicitly")

    size: int | None
    if rootfs.suffix == ".gz":
        compressed_sha = sha256_file(rootfs)
        expected_compressed = manifest.get("compressed_sha256") or sums.get(rootfs.name)
        if expected_compressed and compressed_sha != expected_compressed:
            raise SystemExit("compressed rootfs SHA-256 does not match the manifest/SHA256SUMS")
        size = args.rootfs_size or manifest.get("rootfs_size")
    else:
        size = args.rootfs_size or rootfs.stat().st_size
    if size is not None and (size % 4096 or size > USERDATA_SECTORS * 512):
        raise SystemExit("rootfs size is not 4096-aligned or exceeds userdata")
    expected_rootfs = manifest.get("rootfs_sha256")
    expected_boot = manifest.get("boot_sha256") or sums.get(boot.name)
    if expected_boot and expected_boot != boot_sha:
        raise SystemExit("boot SHA-256 does not match the manifest/SHA256SUMS")

    print(f"adb:    {adb}")
    print(f"boot:   {boot.name} {boot_size} bytes sha256={boot_sha}")
    size_label = f"{size} bytes (uncompressed)" if size else "streaming gzip (exact size auto-detected)"
    print(f"rootfs: {rootfs.name} {size_label}")
    print("write order: userdata (rootfs), then boot; recovery/bootloader untouched")

    rooted(adb)
    subprocess.run([adb, "push", str(args.busybox), "/tmp/busybox"],
                   check=True, capture_output=True)
    shell(adb, "/tmp/busybox chmod 755 /tmp/busybox")
    if b"uid=0" not in shell(adb, "/tmp/busybox id"):
        raise SystemExit("root recovery ADB is required")
    if b"M10_ORIGINAL_RECOVERY" not in shell(
            adb, "/tmp/busybox test -x /sbin/recovery && echo M10_ORIGINAL_RECOVERY"):
        raise SystemExit("the original recovery executable is missing")
    check_layout(adb)

    backup_dir = args.backup_dir.expanduser().resolve()
    backup_dir.mkdir(parents=True, exist_ok=True)
    backup = backup_dir / "boot-before.img"
    print("backing up the current boot partition (32 MiB) ...", flush=True)
    current = read_block(adb, BY_NAME_BOOT, BOOT_SECTORS * 512)
    backup.write_bytes(current)
    backup_sha = hashlib.sha256(current).hexdigest()
    (backup_dir / "boot-before.json").write_text(json.dumps({
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "partition": BY_NAME_BOOT,
        "start_lba": BOOT_START,
        "sectors": BOOT_SECTORS,
        "sha256": backup_sha,
        "size": len(current),
        "source": "stock recovery ADB dd readback",
    }, indent=2) + "\n")
    print(f"boot backup: {backup} sha256={backup_sha}")

    if not args.write:
        print("PREFLIGHT_ONLY; add --write --accept-data-loss to install")
        return

    print("writing rootfs to userdata (this erases Android data) ...", flush=True)
    if rootfs.suffix == ".gz":
        stream = gzip.open(rootfs, "rb")
    else:
        stream = rootfs.open("rb")
    try:
        actual = transfer(adb, stream, BY_NAME_USERDATA, size)
    finally:
        stream.close()
    if expected_rootfs and actual != expected_rootfs:
        raise SystemExit("rootfs readback SHA-256 differs from the manifest; boot untouched")
    print("userdata written and verified; writing boot ...", flush=True)
    with boot.open("rb") as stream:
        actual_boot = transfer(adb, stream, BY_NAME_BOOT, boot_size)
    if actual_boot != boot_sha:
        raise SystemExit("boot readback SHA-256 mismatch; restore with --restore-boot")
    shell(adb, "/tmp/busybox sync")
    print("INSTALL_COMPLETE", flush=True)
    print("First boot auto-grows the rootfs (m10-growfs.service). If it failed:\n"
          "  sudo resize2fs /dev/mmcblk0p15", flush=True)
    if not args.no_reboot:
        subprocess.run([adb, "reboot"], check=True)


if __name__ == "__main__":
    main()
