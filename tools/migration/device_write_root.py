# SPDX-License-Identifier: MIT
#!/usr/bin/env python3
"""Executed as root on pmOS: stream a verified Mobian image to userdata only."""
import gzip
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

config = json.loads(Path("/tmp/m10-mobian-install.json").read_text())
if os.geteuid() or config.get("erase_android_userdata") is not True:
    raise SystemExit("Explicit userdata erase authorization required")
if Path("/etc/eben-m10-rootfs").read_text().strip() != "eben-m10":
    raise SystemExit("Wrong board root")
if "ID=mobian" in Path("/etc/os-release").read_text():
    raise SystemExit("Run this from the preserved postmarketOS system")
if not any(line.startswith("/dev/mmcblk0p10 / ext4 ")
           for line in Path("/proc/mounts").read_text().splitlines()):
    raise SystemExit("Expected postmarketOS system partition as current root")
for name, start, sectors in (("mmcblk0p15", 7144512, 114998208),
                             ("mmcblk0p6", 122880, 65536)):
    block = Path("/sys/class/block") / name
    if int((block / "start").read_text()) != start or int((block / "size").read_text()) != sectors:
        raise SystemExit("Physical partition layout changed")
if any(line.split()[0] == "/dev/mmcblk0p15"
       for line in Path("/proc/mounts").read_text().splitlines()):
    raise SystemExit("userdata mounted; stop")
with open("/dev/mmcblk0p6", "rb", buffering=0) as stream:
    if hashlib.sha256(stream.read()).hexdigest() != config["pmos_full_boot_sha256"]:
        raise SystemExit("Current boot differs from the verified rollback backup")
if Path("/sys/class/watchdog/watchdog0/state").read_text().strip() != "inactive":
    raise SystemExit("Existing boot guard active")
print("MOBIAN_ROOT_STREAM_READY", flush=True)
digest = hashlib.sha256()
length = 0
last = 0
with gzip.GzipFile(fileobj=sys.stdin.buffer, mode="rb") as source:
    with open("/dev/mmcblk0p15", "r+b", buffering=0) as destination:
        while data := source.read(4 * 1024**2):
            if length + len(data) > config["rootfs_size"]:
                raise RuntimeError("Image exceeds declared extent")
            digest.update(data)
            view = memoryview(data)
            while view:
                wrote = destination.write(view)
                if not wrote:
                    raise OSError("Short userdata write")
                view = view[wrote:]
            length += len(data)
            if length - last >= 256 * 1024**2:
                print("MOBIAN_ROOT_WRITTEN_MIB", length // 1024**2, flush=True)
                last = length
        os.fsync(destination.fileno())
if length != config["rootfs_size"] or digest.hexdigest() != config["rootfs_sha256"]:
    raise RuntimeError("Stream checksum/size mismatch; PMOS boot unchanged")
verify = hashlib.sha256()
with open("/dev/mmcblk0p15", "rb", buffering=0) as source:
    remaining = length
    while remaining:
        data = source.read(min(remaining, 8 * 1024**2))
        if not data:
            raise OSError("Truncated userdata readback")
        verify.update(data)
        remaining -= len(data)
if verify.hexdigest() != config["rootfs_sha256"]:
    raise RuntimeError("Mobian root readback mismatch; PMOS boot unchanged")
print("MOBIAN_ROOT_READBACK_VERIFIED", flush=True)
check = subprocess.run(["e2fsck", "-pf", "/dev/mmcblk0p15"])
if check.returncode not in (0, 1):
    raise RuntimeError("New root filesystem check failed; PMOS boot unchanged")
subprocess.run(["resize2fs", "/dev/mmcblk0p15"], check=True)
subprocess.run(["sync"], check=True)
print("MOBIAN_ROOT_EXPANDED_TO_USERDATA", flush=True)
print("MOBIAN_ROOT_INSTALL_COMPLETE", flush=True)
