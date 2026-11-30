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


def transfer(adb: str, source, destination: str, size: int, *,
             chunk: int = CHUNK, journal=None) -> str:
    """Write `size` bytes from a file path or binary stream to `destination`.

    Returns the SHA-256 of the uncompressed source.
    """
    if destination not in ALLOWED:
        raise ValueError(f"destination not reviewed: {destination}")
    start, sectors = ALLOWED[destination]
    if layout(adb, destination.rsplit("/", 1)[-1]) != [str(start), str(sectors)]:
        raise RuntimeError(f"physical layout changed for {destination}")
    if size <= 0 or size % 4096:
        raise ValueError("image size must be a positive multiple of 4096")
    if size > sectors * 512:
        raise ValueError("image is larger than the destination partition")
    close = False
    if not hasattr(source, "read"):
        source = Path(source).open("rb")
        close = True
    digest = hashlib.sha256()
    offset = 0
    last = time.monotonic()
    try:
        with tempfile.TemporaryDirectory(prefix="m10-flash-chunk-") as temp:
            local = Path(temp) / "chunk.bin"
            while offset < size:
                data = _read_chunk(source, min(chunk, size - offset))
                if not data:
                    raise RuntimeError("source ended before the declared size")
                if len(data) % 4096:
                    if offset + len(data) != size:
                        raise RuntimeError("unaligned chunk in the middle of the image")
                    data += b"\0" * (-len(data) % 4096)
                local.write_bytes(data)
                subprocess.run([adb, "push", str(local), REMOTE], check=True,
                               capture_output=True, timeout=90)
                expected = hashlib.sha256(data).hexdigest()
                remote = shell(adb, f"/tmp/busybox sha256sum {REMOTE}").split()[0].decode()
                if remote != expected:
                    raise RuntimeError(f"RAM upload checksum mismatch at {offset}")
                shell(adb, f"/tmp/busybox dd if={REMOTE} of={destination} bs=4096 "
                           f"seek={offset // 4096} conv=notrunc,fsync", timeout=120)
                actual = shell(adb, f"/tmp/busybox dd if={destination} bs=4096 "
                                   f"skip={offset // 4096} count={len(data) // 4096} "
                                   "2>/dev/null", timeout=90)
                if actual != data:
                    raise RuntimeError(f"destination readback mismatch at {offset}")
                digest.update(data)
                offset += len(data)
                if journal:
                    journal(offset, size)
                if time.monotonic() - last >= 10 or offset == size:
                    print(f"{Path(destination).name}: {offset // 1048576}/"
                          f"{size // 1048576} MiB written and read back", flush=True)
                    last = time.monotonic()
            shell(adb, f"/tmp/busybox rm -f {REMOTE}")
    finally:
        if close:
            source.close()
    return digest.hexdigest()
