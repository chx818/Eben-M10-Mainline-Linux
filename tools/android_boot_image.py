# SPDX-License-Identifier: MIT
#!/usr/bin/env python3
"""Build/verify legacy Android headers with a Rockchip resource second stage.

No flash operations. Bootloader support is established by inspecting the stock
binary, but on-device execution remains an independent test.
"""
import argparse
import hashlib
import json
import struct
from pathlib import Path

PAGE = 2048


def pad(data):
    return data + b"\0" * (-len(data) % PAGE)


def pack(kernel, ramdisk, second, cmdline=b""):
    if len(cmdline) >= 512:
        raise ValueError("Legacy header command line must fit 511 bytes")
    digest = hashlib.sha1()
    for data in (kernel, ramdisk, second):
        digest.update(data)
        digest.update(struct.pack("<I", len(data)))
    header = struct.pack("<8s10I16s512s32s", b"ANDROID!",
                         len(kernel), 0x00280000, len(ramdisk), 0x05bf0000,
                         len(second), 0, 0x00200000, PAGE, 0, 0,
                         b"eben-m10", cmdline,
                         digest.digest().ljust(32, b"\0"))
    # Rockchip's SecureNSModeBootImageShaCheck also hashes tags_addr, page_size,
    # unused[2], name and cmdline. Plain AOSP mkbootimg SHA-1 is insufficient.
    digest.update(header[32:576])
    header = header[:576] + digest.digest().ljust(32, b"\0")
    return pad(header) + pad(kernel) + pad(ramdisk) + pad(second)


def unpack(data):
    header = struct.unpack_from("<8s10I16s512s32s", data)
    if header[0] != b"ANDROID!" or header[8] != PAGE:
        raise ValueError("Unexpected Android magic/page size")
    sizes = (header[1], header[3], header[5])
    chunks, pos = [], PAGE
    digest = hashlib.sha1()
    for size in sizes:
        payload = data[pos:pos+size]
        if len(payload) != size:
            raise ValueError("Truncated Android payload")
        chunks.append(payload)
        digest.update(payload)
        digest.update(struct.pack("<I", size))
        pos += (size+PAGE-1)//PAGE*PAGE
    digest.update(data[32:576])
    if header[-1] != digest.digest().ljust(32, b"\0"):
        raise ValueError("Rockchip Android image SHA-1 ID mismatch")
    if pos != len(data):
        raise ValueError("Trailing or incomplete image pages")
    if chunks[2][:4] != b"RSCE":
        raise ValueError("Second payload must be Rockchip resource format")
    return chunks


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--kernel", required=True, type=Path)
    p.add_argument("--initramfs", required=True, type=Path)
    p.add_argument("--resource", required=True, type=Path)
    p.add_argument("--output", required=True, type=Path)
    p.add_argument("--limit-mib", default=32, type=int)
    args = p.parse_args()
    inputs = [path.read_bytes() for path in (args.kernel, args.initramfs, args.resource)]
    data = pack(*inputs)
    if len(data) > args.limit_mib*1024*1024:
        raise SystemExit(f"Combined image exceeds {args.limit_mib} MiB")
    if unpack(data) != inputs:
        raise SystemExit("Round-trip payload mismatch")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(data)
    result = dict(size=len(data), sha256=hashlib.sha256(data).hexdigest(),
                  kernel_size=len(inputs[0]), ramdisk_size=len(inputs[1]),
                  resource_size=len(inputs[2]), stock_bootloader_addresses=True,
                  header_hash="Rockchip SHA-1 (includes header fields)",
                  hardware_tested=False)
    args.output.with_suffix(".json").write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
