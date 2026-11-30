#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Download, verify and extract the Linux source tree used by this port."""
from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import tarfile
import urllib.request
from pathlib import Path

from m10_common import (
    BUILD, DOWNLOADS, KERNEL_SHA256, KERNEL_TARBALL, KERNEL_URL, KERNEL_VERSION,
    sha256_file,
)


def download(url: str, target: Path, no_proxy: bool) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({}) if no_proxy else urllib.request.ProxyHandler())
    print(f"downloading {url}")
    with opener.open(url, timeout=120) as response, target.with_suffix(".part").open("wb") as stream:
        shutil.copyfileobj(response, stream, length=4 * 1024 * 1024)
    target.with_suffix(".part").replace(target)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default=KERNEL_URL)
    parser.add_argument("--tarball", type=Path)
    parser.add_argument("--source", type=Path, default=BUILD / f"linux-{KERNEL_VERSION}")
    parser.add_argument("--no-proxy", action="store_true")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    source = args.source.expanduser().resolve()
    tarball = (args.tarball.expanduser().resolve() if args.tarball
               else Path(os.environ["M10_LINUX_TARBALL"]).expanduser().resolve()
               if os.environ.get("M10_LINUX_TARBALL")
               else DOWNLOADS / KERNEL_TARBALL)
    if source.is_dir() and not args.force:
        print(f"kernel source exists: {source}")
        return
    if not tarball.exists():
        download(args.url, tarball, args.no_proxy)
    actual = sha256_file(tarball)
    if actual != KERNEL_SHA256:
        raise SystemExit(f"kernel tarball SHA-256 mismatch: {actual}")
    if source.exists():
        shutil.rmtree(source)
    print(f"extracting {tarball}")
    source.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(tarball, "r:xz") as archive:
        for member in archive:
            raw_name = member.name
            if raw_name.startswith("/") or ".." in Path(raw_name).parts:
                raise SystemExit(f"unsafe tar member: {member.name}")
        archive.extractall(source.parent, filter="data")
    extracted = source.parent / f"linux-{KERNEL_VERSION}"
    if extracted != source:
        if source.exists():
            shutil.rmtree(source)
        extracted.rename(source)
    print(f"verified and extracted: {source}")


if __name__ == "__main__":
    main()
