#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Install the Mobian rootfs/boot image from a running postmarketOS install.

This is a *migration* helper for devices that already run the project's
postmarketOS image on /dev/mmcblk0p10.  It is not the general first-time
installer: it requires a verified local backup of the pmOS boot/system
partitions (M10_BACKUP_DIR) so the operation can be rolled back.

Environment:
    M10_DIST          directory with install-manifest.json and the images
    M10_BACKUP_DIR    directory containing manifest.json and the pmOS backups
    M10_HOST/M10_USER/M10_PASSWORD  SSH/sudo credentials
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools"))
from usb_ssh import USBSSH  # noqa: E402

DIST = Path(os.environ.get("M10_DIST", REPO / "dist")).expanduser().resolve()
BACKUP = Path(os.environ.get("M10_BACKUP_DIR", REPO / "dist" / "pmos-backup")).expanduser().resolve()
LOG_DIR = Path(os.environ.get("M10_LOG_DIR", REPO / "dist" / "logs")).expanduser().resolve()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(8 * 1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def load_config() -> dict:
    """Accept both the old combined manifest and the split build manifests."""
    combined = DIST / "install-manifest.json"
    if combined.is_file():
        return json.loads(combined.read_text(encoding="utf-8"))
    rootfs = json.loads((DIST / "rootfs-manifest.json").read_text(encoding="utf-8"))
    boot = json.loads((DIST / "boot-manifest.json").read_text(encoding="utf-8"))
    return {**rootfs, **boot}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("root", "boot"))
    parser.add_argument("--allow-reflash-rollback", action="store_true",
                        help="no local pmOS backup: rollback means re-running the "
                             "Android -> pmOS step")
    args = parser.parse_args()

    config = load_config()
    config.setdefault("erase_android_userdata", True)
    if not args.allow_reflash_rollback:
        # The split build manifests do not carry the pmOS boot hash; derive it
        # from the required local rollback backup.
        config.setdefault("pmos_full_boot_sha256", sha256_file(BACKUP / "boot-full.img"))
        backup = json.loads((BACKUP / "manifest.json").read_text())
        assert "system-full.img.gz" in backup["verified_files"], "complete pmOS rollback required"
        for filename in ("boot-full.img", "system-full.img.gz"):
            path = BACKUP / filename
            with path.open("rb") as source:
                assert hashlib.file_digest(source, "sha256").hexdigest() == \
                    backup["verified_files"][filename]["sha256"]

    client = USBSSH(REPO)
    client.connect(attempts=2)
    if args.allow_reflash_rollback:
        current = client.root("sha256sum /dev/mmcblk0p6")
        match = re.search(r"\b[0-9a-f]{64}\b", current)
        if not match:
            raise SystemExit("could not read the current boot hash")
        config["pmos_full_boot_sha256"] = match.group(0)
        print("WARNING: no local pmOS backup; rollback expects re-running "
              "install_pmos_from_android.py", flush=True)
    print(client.root(
        "test \"$(cat /sys/class/block/mmcblk0p15/start)\" = 7144512\n"
        "test \"$(cat /sys/class/block/mmcblk0p15/size)\" = 114998208\n"
        "grep '^/dev/mmcblk0p10 / ext4 ' /proc/mounts\n"
        "cat /sys/class/watchdog/watchdog0/state\n"
        "df -h /tmp\n"), flush=True)
    sftp = client.client.open_sftp()

    def upload(path: Path, target: str) -> None:
        last = [0]

        def progress(done, total):
            if done - last[0] >= 64 * 1024 ** 2:
                print("UPLOADED_MIB", done // 1024 ** 2, "/", total // 1024 ** 2, flush=True)
                last[0] = done

        sftp.put(str(path), target, callback=progress)

    LOG_DIR.mkdir(parents=True, exist_ok=True)
    logpath = "/tmp/m10-mobian-install.log"
    if args.phase == "root":
        compressed = DIST / config["rootfs_file"]
        with compressed.open("rb") as source:
            assert hashlib.file_digest(source, "sha256").hexdigest() == config["compressed_sha256"]
        check = client.root("df -Pk /tmp | tail -n 1\n")
        free_kib = int(check.strip().splitlines()[-1].split()[3])
        assert config["compressed_size"] + 64 * 1024 ** 2 < free_kib * 1024
        upload(compressed, "/tmp/m10-mobian-rootfs.img.gz")
        upload(REPO / "tools/migration/device_write_root.py", "/tmp/m10-mobian-device-write.py")
        descriptor, merged_name = tempfile.mkstemp(prefix="m10-install-", suffix=".json")
        os.close(descriptor)
        merged = Path(merged_name)
        merged.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
        try:
            upload(merged, "/tmp/m10-mobian-install.json")
        finally:
            merged.unlink(missing_ok=True)
        print(client.root(
            "echo '" + config["compressed_sha256"] +
            "  /tmp/m10-mobian-rootfs.img.gz' | sha256sum -c -\n"
            "nohup python3 -u /tmp/m10-mobian-device-write.py "
            "</tmp/m10-mobian-rootfs.img.gz >" + logpath + " 2>&1 &\n"), flush=True)
        previous = ""
        deadline = time.monotonic() + 1200
        while time.monotonic() < deadline:
            with sftp.open(logpath) as stream:
                text = stream.read().decode(errors="replace")
            if text != previous:
                print(text[len(previous):], end="", flush=True)
                previous = text
            if "MOBIAN_ROOT_INSTALL_COMPLETE" in text:
                (LOG_DIR / "device-root-install.log").write_text(text, encoding="utf-8")
                print("ROOT_READY_BOOT_STILL_PMOS", flush=True)
                break
            if "Traceback" in text or "stop" in text or "required" in text:
                raise RuntimeError(text)
            time.sleep(5)
        else:
            raise RuntimeError("root install timed out; current boot remains pmOS")
    else:
        with sftp.open(logpath) as stream:
            text = stream.read().decode(errors="replace")
        assert "MOBIAN_ROOT_INSTALL_COMPLETE" in text
        path = DIST / config["boot_file"]
        with path.open("rb") as source:
            assert hashlib.file_digest(source, "sha256").hexdigest() == config["boot_sha256"]
        upload(path, "/tmp/m10-mobian-boot.img")
        script = f"""
test "$(cat /sys/class/block/mmcblk0p6/start)" = 122880
test "$(cat /sys/class/block/mmcblk0p6/size)" = 65536
echo '{config["pmos_full_boot_sha256"]}  /dev/mmcblk0p6' | sha256sum -c -
echo '{config["boot_sha256"]}  /tmp/m10-mobian-boot.img' | sha256sum -c -
mkdir -p /tmp/m10-mobian-root-check
mount -t ext4 -o ro /dev/mmcblk0p15 /tmp/m10-mobian-root-check
test "$(cat /tmp/m10-mobian-root-check/etc/eben-m10-build-id)" = '{config["build_id"]}'
test -x /tmp/m10-mobian-root-check/usr/lib/systemd/systemd
umount /tmp/m10-mobian-root-check
dd if=/tmp/m10-mobian-boot.img of=/dev/mmcblk0p6 bs=4M conv=fsync
head -c {config["boot_size"]} /dev/mmcblk0p6 | sha256sum
sync
"""
        result = client.root(script, timeout=100)
        print(result, flush=True)
        assert config["boot_sha256"] in result.splitlines()[-1], "boot readback mismatch"
        (LOG_DIR / "device-boot-install.txt").write_text(result, encoding="utf-8")
        print(client.root(
            "rm -f /tmp/m10-mobian-rootfs.img.gz\n"
            "nohup sh -c 'sleep 2; reboot' >/tmp/m10-mobian-reboot.log 2>&1 </dev/null &\n"),
            flush=True)
        print("MOBIAN_BOOT_INSTALLED_REBOOT_SCHEDULED", flush=True)
    client.close()


if __name__ == "__main__":
    main()
