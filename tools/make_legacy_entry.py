#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Build the checked legacy-loader trampoline required by the stock U-Boot.

The stock RK3399 bootloader jumps to 0x00280000 and expects the old 0x80000
text_offset layout.  A modern arm64 Image has text_offset=0 and must be copied
to a 2 MiB aligned address.  This trampoline is prepended to the kernel inside
the Android boot image; it performs the copy in place and enters the kernel.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import struct
import subprocess
import tempfile
from pathlib import Path

from m10_common import BUILD, REPO, cross_tool

SOURCE_ADDRESS = 0x00280000
INITRD_ADDRESS = 0x05BF0000


def build(kernel: Path, output: Path, work: Path) -> dict:
    data = kernel.read_bytes()
    text_offset, effective = struct.unpack_from("<QQ", data, 8)
    if data[56:60] != b"ARM\x64" or text_offset not in (0, 0x80000):
        raise SystemExit("expected an arm64 Image with text_offset 0 or 0x80000")
    destination = 0x02000000 + text_offset
    copy_size = (len(data) + 15) & ~15
    if SOURCE_ADDRESS + 4096 + copy_size > destination:
        raise SystemExit("trampoline copy source overlaps its destination")
    if destination + effective >= INITRD_ADDRESS:
        raise SystemExit("relocated kernel may overlap the stock initrd address")
    if (destination - text_offset) % (2 * 1024 * 1024):
        raise SystemExit("relocation destination base is not 2 MiB aligned")

    work.mkdir(parents=True, exist_ok=True)
    (work / "Image.padded").write_bytes(data + b"\0" * (copy_size - len(data)))
    (work / "shim-config.inc").write_text(
        f".equ KERNEL_COPY_SIZE, {copy_size}\n"
        f".equ KERNEL_EFFECTIVE_SIZE, {effective}\n"
        f".equ KERNEL_DESTINATION, {destination}\n",
        newline="\n",
    )
    shutil.copy2(REPO / "kernel" / "legacy-entry.S", work / "legacy-entry.S")
    subprocess.run([cross_tool("as"), "-o", "legacy-entry.o", "legacy-entry.S"], cwd=work, check=True)
    subprocess.run([cross_tool("ld"), "-Ttext=0", "-o", "legacy-entry.elf", "legacy-entry.o"],
                   cwd=work, check=True)
    subprocess.run([cross_tool("objcopy"), "-O", "binary", "legacy-entry.elf", "Image.legacy-entry"],
                   cwd=work, check=True)
    result = (work / "Image.legacy-entry").read_bytes()
    if result[4096:4096 + len(data)] != data:
        raise SystemExit("embedded kernel differs from the input Image")
    if result[56:60] != b"ARM\x64" or struct.unpack_from("<Q", result, 8)[0] != 0x80000:
        raise SystemExit("legacy Image header mismatch")

    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(result)
    disassembly = subprocess.check_output([cross_tool("objdump"), "-d", "legacy-entry.o"], cwd=work)
    (work / "legacy-entry-disassembly.txt").write_bytes(disassembly)
    metadata = {
        "legacy_load_address": hex(SOURCE_ADDRESS),
        "legacy_header_text_offset": "0x80000",
        "modern_load_address": hex(destination),
        "modern_header_text_offset": hex(text_offset),
        "modern_image_size": effective,
        "initrd_address_from_stock": hex(INITRD_ADDRESS),
        "unmodified_kernel_sha256": hashlib.sha256(data).hexdigest(),
        "shim_payload_sha256": hashlib.sha256(result).hexdigest(),
        "embedded_kernel_identical": True,
        "source_destination_overlap": False,
        "kernel_initrd_overlap": False,
        "firmware_mmu_off_entry_required": True,
        "hardware_tested": False,
    }
    output.with_suffix(".json").write_text(json.dumps(metadata, indent=2) + "\n")
    return metadata


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kernel", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--workdir", type=Path)
    args = parser.parse_args()
    kernel = args.kernel.expanduser().resolve()
    output = (args.output or kernel.parent / "Image.legacy-entry").expanduser().resolve()
    work = (args.workdir or BUILD / "legacy-entry").expanduser().resolve()
    metadata = build(kernel, output, work)
    print(json.dumps(metadata, indent=2))


if __name__ == "__main__":
    main()
