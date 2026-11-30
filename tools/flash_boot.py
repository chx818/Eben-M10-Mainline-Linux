#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Preflight, back up and flash an M10 boot image over SSH.

This is the procedure used during development: boot the running Mobian/pmOS
system, copy the image to /tmp, back up the current boot partition, write it,
then read it back and compare SHA-256.  It never touches the bootloader,
recovery or userdata.

    export M10_HOST=172.16.42.1 M10_USER=m10 M10_PASSWORD='...'
    python3 tools/flash_boot.py --image dist/mobian-m10-boot.img
    python3 tools/flash_boot.py --image dist/mobian-m10-boot.img --write --reboot

Without --write it only prints the preflight.  The default boot partition is
/dev/mmcblk0p6 (LBA 122880); the script verifies that layout before writing.
"""
from __future__ import annotations

import argparse
import hashlib
import posixpath
import re
from pathlib import Path

from usb_ssh import USBSSH

DEFAULT_PARTITION = "/dev/mmcblk0p6"
DEFAULT_BACKUP = "/var/lib/m10-backups/flash-boot"
BOOT_START = 122880
BOOT_BACKUP_MIB = 32


def last_sha256(text: str) -> str:
    match = re.search(r"\b[0-9a-f]{64}\b", text)
    if not match:
        raise RuntimeError("device did not return a SHA-256")
    return match.group(0)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", type=Path, required=True)
    parser.add_argument("--partition", default=DEFAULT_PARTITION)
    parser.add_argument("--backup-dir", default=DEFAULT_BACKUP)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--reboot", action="store_true")
    args = parser.parse_args()

    image = args.image.expanduser().resolve()
    if not image.is_file():
        raise SystemExit(f"missing image: {image}")
    data = image.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if len(data) % 4096 or len(data) > 32 * 1024 ** 2:
        raise SystemExit("boot image must be 4096-aligned and fit the 32 MiB partition")
    mib = (len(data) + 1024 * 1024 - 1) // (1024 * 1024)
    print(f"image {image.name}: {len(data)} bytes, sha256={digest}")

    client = USBSSH()
    client.connect(attempts=2)
    try:
        preflight = client.root(
            "set -eu\n"
            "test \"$(cat /etc/eben-m10-rootfs 2>/dev/null || true)\" = eben-m10 || "
            "{ echo WRONG_BOARD; exit 1; }\n"
            f"test \"$(cat /sys/class/block/{args.partition.rsplit('/', 1)[-1]}/start)\" = {BOOT_START} || "
            "{ echo UNEXPECTED_BOOT_LAYOUT; exit 1; }\n"
            f"echo boot_sectors=$(cat /sys/class/block/{args.partition.rsplit('/', 1)[-1]}/size)\n"
            "uname -r\n"
            f"echo current_sha=$(dd if={args.partition} bs=1M count={mib} 2>/dev/null | sha256sum | cut -d' ' -f1)\n"
            "df -Pk /tmp | tail -n 1\n")
        print(preflight)
        if not args.write:
            print("PREFLIGHT_ONLY; add --write to flash")
            return

        remote = "/tmp/m10-flash-boot.img"
        backup = posixpath.join(args.backup_dir, "boot-before.img")
        print(client.root(
            "set -eu\n"
            f"mkdir -p {args.backup_dir}\n"
            f"dd if={args.partition} of={backup} bs=1M count={BOOT_BACKUP_MIB} conv=fsync\n"
            f"sha256sum {backup}\n"), flush=True)

        sftp = client.client.open_sftp()
        try:
            sftp.put(str(image), remote)
        finally:
            sftp.close()
        remote_sha = last_sha256(client.root(f"sha256sum {remote}"))
        if remote_sha != digest:
            raise RuntimeError("uploaded image hash mismatch")
        print("uploaded image verified", flush=True)
        print(client.root(
            "set -eu\n"
            f"dd if={remote} of={args.partition} bs=1M conv=fsync\n"
            "sync\n"
            f"dd if={args.partition} bs=1M count={mib} 2>/dev/null | head -c {len(data)} | sha256sum\n"
            f"rm -f {remote}\n", timeout=180), flush=True)

        readback = client.root(
            f"dd if={args.partition} bs=1M count={mib} 2>/dev/null | head -c {len(data)} | sha256sum")
        if digest not in readback:
            raise RuntimeError("boot readback mismatch; original backup kept at " + backup)
        print("BOOT_WRITTEN_AND_VERIFIED", flush=True)
        if args.reboot:
            client.root("nohup sh -c 'sleep 2; reboot' >/tmp/m10-flash-reboot.log 2>&1 </dev/null &")
            print("REBOOT_SCHEDULED", flush=True)
    finally:
        client.close()


if __name__ == "__main__":
    main()
