#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Download and verify the official Mobian Rockchip image used as rootfs seed.

The image is downloaded in bounded, resumable 16 MiB ranges and checked against
the SHA-256 published for Mobian 13.0.  It is never modified in place; the
build script copies its ext4 partition into a new image.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import time
import urllib.request
from pathlib import Path

from m10_common import (
    DOWNLOADS, MOBIAN_IMAGE, MOBIAN_IMAGE_BYTES, MOBIAN_SHA256, MOBIAN_URL, sha256_file,
)

BLOCK = 16 * 1024 * 1024


def fetch_chunk(index: int, url: str, size: int, directory: Path, opener) -> int:
    start = index * BLOCK
    end = min(size, start + BLOCK) - 1
    target = directory / f"{index:04d}"
    if target.exists() and target.stat().st_size == end - start + 1:
        return index
    for attempt in range(4):
        try:
            request = urllib.request.Request(url, headers={"Range": f"bytes={start}-{end}"})
            with opener.open(request, timeout=90) as response:
                if response.status != 206:
                    raise RuntimeError("server did not honor byte ranges")
                expected = f"bytes {start}-{end}/{size}"
                if response.headers.get("Content-Range") != expected:
                    raise RuntimeError(f"unexpected Content-Range: {response.headers.get('Content-Range')}")
                part = target.with_suffix(".part")
                with part.open("wb") as stream:
                    while data := response.read(1024 * 1024):
                        stream.write(data)
            if target.with_suffix(".part").stat().st_size != end - start + 1:
                raise RuntimeError("truncated chunk")
            target.with_suffix(".part").replace(target)
            return index
        except Exception:
            if attempt == 3:
                raise
            time.sleep(2 * (attempt + 1))
    return index


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default=MOBIAN_URL)
    parser.add_argument("--output", type=Path, default=DOWNLOADS / MOBIAN_IMAGE)
    parser.add_argument("--workers", type=int, default=10)
    parser.add_argument("--no-proxy", action="store_true", help="ignore proxy environment variables")
    args = parser.parse_args()

    output = args.output.expanduser().resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    chunks = output.parent / "mobian-download-chunks"
    chunks.mkdir(exist_ok=True)

    if output.exists() and output.stat().st_size == MOBIAN_IMAGE_BYTES:
        if sha256_file(output) == MOBIAN_SHA256:
            print(f"already verified: {output}")
            return

    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({}) if args.no_proxy else urllib.request.ProxyHandler())
    count = (MOBIAN_IMAGE_BYTES + BLOCK - 1) // BLOCK
    started = time.monotonic()
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = [pool.submit(fetch_chunk, index, args.url, MOBIAN_IMAGE_BYTES, chunks, opener)
                   for index in range(count)]
        for completed, _ in enumerate(concurrent.futures.as_completed(futures), 1):
            if completed % 5 == 0 or completed == count:
                print(f"chunks {completed}/{count} ({int(time.monotonic() - started)}s)", flush=True)

    digest = hashlib.sha256()
    assembled = output.with_suffix(".assembled")
    with assembled.open("wb") as stream:
        for index in range(count):
            data = (chunks / f"{index:04d}").read_bytes()
            digest.update(data)
            stream.write(data)
    if digest.hexdigest() != MOBIAN_SHA256:
        assembled.unlink(missing_ok=True)
        raise SystemExit("SHA-256 mismatch for the official Mobian image")
    assembled.replace(output)
    metadata = {
        "source": args.url,
        "sha256": MOBIAN_SHA256,
        "size": MOBIAN_IMAGE_BYTES,
        "checksum_verified": True,
        "gpg_signer": "782C6C58B583FE966CEE44EBF8BDAB78BEE246C2",
        "gpg_note": "Mobian publishes a detached signature; verify it separately when provided.",
    }
    output.with_suffix(".json").write_text(json.dumps(metadata, indent=2) + "\n")
    print(f"verified: {output}")


if __name__ == "__main__":
    main()
