#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Chunked ADB transfer to a reviewed block device from the stock recovery.

The stock recovery's adbd cannot stream a multi-GB image through `adb shell`
stdin reliably.  This module uses the mechanism validated on this tablet for
the postmarketOS install: push an 8 MiB chunk into recovery RAM, verify its
SHA-256, `dd` it to the destination offset, then read the same range back and
compare byte-for-byte before moving on.

Only the two destinations reviewed for the M10 install are allowed.  Callers
must verify the partition layout and obtain explicit user consent first.
"""
from __future__ import annotations

import hashlib
import subprocess
import tempfile
import time
from pathlib import Path

BY_NAME = "/dev/block/platform/fe330000.sdhci/by-name/"
ALLOWED = {
    BY_NAME + "boot": (122880, 65536),
    BY_NAME + "system": (811008, 6291456),
    BY_NAME + "userdata": (7144512, 114998208),
}
CHUNK = 8 * 1024 * 1024
ZERO_CHUNK = b"\x00" * CHUNK
REMOTE = "/tmp/m10-upload-chunk.bin"


def _read_chunk(stream, want: int) -> bytes:
    """Read exactly `want` bytes unless EOF is reached first."""
    parts = []
    remaining = want
    while remaining:
        piece = stream.read(remaining)
        if not piece:
            break
        parts.append(piece)
        remaining -= len(piece)
    return b"".join(parts)


def run(adb: str, arguments, *, timeout=60, capture=True) -> bytes:
    return subprocess.check_output([adb, *arguments], timeout=timeout,
                                   stderr=subprocess.DEVNULL if capture else None)


def shell(adb: str, command: str, timeout=60) -> bytes:
    return run(adb, ["exec-out", "sh", "-c", command], timeout=timeout)


def resolve(adb: str, name: str) -> str:
    path = shell(adb, f"/tmp/busybox readlink -f {BY_NAME}{name}").decode().strip()
    if not path.startswith("/dev/block/") or not path.rsplit("/", 1)[-1].startswith("mmcblk"):
        raise RuntimeError(f"unexpected {name} resolution: {path!r}")
    return path


def layout(adb: str, name: str) -> list[str]:
    resolved = resolve(adb, name)
    block = resolved.rsplit("/", 1)[-1]
    return shell(adb, f"/tmp/busybox cat /sys/class/block/{block}/start "
                      f"/sys/class/block/{block}/size").decode().splitlines()


def read_block(adb: str, destination: str, size: int, chunk: int = CHUNK) -> bytes:
    data = bytearray()
    offset = 0
    while offset < size:
        length = min(chunk, size - offset)
        data.extend(shell(adb, f"/tmp/busybox dd if={destination} bs=4096 "
                               f"skip={offset // 4096} count={length // 4096} "
                               "2>/dev/null", timeout=90))
        offset += length
    return bytes(data)


def transfer(adb: str, source, destination: str, size: int | None, *,
             chunk: int = CHUNK, journal=None) -> str:
    """Write bytes from a file path or binary stream to `destination`.

    All-zero chunks are written locally via /dev/zero inside recovery instead of
    pushing megabytes of zeros over USB 2.0, and every chunk is verified with
    an on-device SHA-256 readback rather than streaming gigabytes back over ADB.
    Returns the SHA-256 of the uncompressed source.
    """
    if destination not in ALLOWED:
        raise ValueError(f"destination not reviewed: {destination}")
    start, sectors = ALLOWED[destination]
    max_bytes = sectors * 512
    if layout(adb, destination.rsplit("/", 1)[-1]) != [str(start), str(sectors)]:
        raise RuntimeError(f"physical layout changed for {destination}")
    if size is not None:
        if size <= 0 or size % 4096:
            raise ValueError("image size must be a positive multiple of 4096")
        if size > max_bytes:
            raise ValueError("image is larger than the destination partition")
    has_dev_zero = b"DEV_ZERO_OK" in shell(
        adb, "/tmp/busybox test -c /dev/zero && echo DEV_ZERO_OK || true")
    close = False
    if not hasattr(source, "read"):
        source = Path(source).open("rb")
        close = True
    digest = hashlib.sha256()
    offset = 0
    started = time.monotonic()
    last = started
    name = Path(destination).name
    try:
        with tempfile.TemporaryDirectory(prefix="m10-flash-chunk-") as temp:
            local = Path(temp) / "chunk.bin"
            while size is None or offset < size:
                want = chunk if size is None else min(chunk, size - offset)
                data = _read_chunk(source, want)
                if not data:
                    if size is not None:
                        raise RuntimeError("source ended before the declared size")
                    break
                if len(data) % 4096:
                    if size is not None and offset + len(data) != size:
                        raise RuntimeError("unaligned chunk in the middle of the image")
                    data += b"\0" * (-len(data) % 4096)
                if offset + len(data) > max_bytes:
                    raise ValueError("image exceeds the destination partition")
                expected = hashlib.sha256(data).hexdigest()
                blocks = len(data) // 4096
                seek = offset // 4096
                if has_dev_zero and data == ZERO_CHUNK[:len(data)]:
                    shell(adb, f"/tmp/busybox dd if=/dev/zero of={destination} "
                               f"bs=4096 seek={seek} count={blocks} conv=notrunc,fsync",
                          timeout=120)
                else:
                    local.write_bytes(data)
                    subprocess.run([adb, "push", str(local), REMOTE], check=True,
                                   capture_output=True, timeout=120)
                    remote = shell(adb, f"/tmp/busybox sha256sum {REMOTE}").split()[0].decode()
                    if remote != expected:
                        raise RuntimeError(f"RAM upload checksum mismatch at {offset}")
                    shell(adb, f"/tmp/busybox dd if={REMOTE} of={destination} bs=4096 "
                               f"seek={seek} conv=notrunc,fsync", timeout=120)
                readback = shell(
                    adb,
                    f"/tmp/busybox dd if={destination} bs=4096 skip={seek} "
                    f"count={blocks} 2>/dev/null | /tmp/busybox sha256sum",
                    timeout=120,
                ).split()[0].decode()
                if readback != expected:
                    raise RuntimeError(f"destination readback mismatch at {offset}")
                digest.update(data)
                offset += len(data)
                if journal:
                    journal(offset, size or offset)
                now = time.monotonic()
                if now - last >= 5 or (size is not None and offset == size):
                    elapsed = max(now - started, 0.1)
                    mib_done = offset // 1048576
                    speed = (offset / 1048576) / elapsed
                    if size:
                        pct = offset * 100.0 / size
                        eta = int((size - offset) / (offset / elapsed)) if offset else 0
                        print(f"{name}: {mib_done}/{size // 1048576} MiB ({pct:.1f}%, "
                              f"{speed:.1f} MiB/s, ETA ~{eta // 60}m{eta % 60:02d}s)", flush=True)
                    else:
                        print(f"{name}: {mib_done} MiB written & verified ({speed:.1f} MiB/s)",
                              flush=True)
                    last = now
            if offset == 0:
                raise RuntimeError("source image was empty")
            shell(adb, f"/tmp/busybox rm -f {REMOTE}")
    finally:
        if close:
            source.close()
    if size is None:
        print(f"{name}: {offset // 1048576} MiB total written & verified", flush=True)
    return digest.hexdigest()
