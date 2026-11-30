# SPDX-License-Identifier: MIT
#!/usr/bin/env python3
"""Pack legacy Rockchip KRNL/RSCE images, with stock-dump compatibility checks."""
import argparse
import hashlib
import json
import struct
from pathlib import Path


def rkcrc(data):
    table = []
    for i in range(256):
        value = i << 24
        for _ in range(8):
            value = ((value << 1) ^ (0x04C10DB7 if value & 0x80000000 else 0)) & 0xFFFFFFFF
        table.append(value)
    crc = 0
    for b in data:
        crc = ((crc << 8) & 0xFFFFFFFF) ^ table[(crc >> 24) ^ b]
    return crc


def krnl(payload):
    return b"KRNL" + struct.pack("<I", len(payload)) + payload + struct.pack("<I", rkcrc(payload))


def unpack_krnl(data):
    if data[:4] != b"KRNL":
        raise ValueError("Not a KRNL image")
    size = struct.unpack_from("<I", data, 4)[0]
    if len(data) < size + 12:
        raise ValueError("Truncated KRNL image")
    payload = data[8:8+size]
    actual = struct.unpack_from("<I", data, 8+size)[0]
    if rkcrc(payload) != actual:
        raise ValueError(f"Rockchip CRC mismatch: expected {actual:08x}, computed {rkcrc(payload):08x}")
    return payload


def resource(dtb, extras=()):
    files = [("rk-kernel.dtb", dtb), *extras]
    result = bytearray((1+len(files))*512)
    result[:4] = b"RSCE"
    # version=0, compatible_version=0, header=1, table offset=1, entry=1
    struct.pack_into("<HHBBBBI", result, 4, 0, 0, 1, 1, 1, 0, len(files))
    for i, (name, data) in enumerate(files):
        encoded = name.encode()
        if len(encoded) >= 256:
            raise ValueError("Resource filename too long")
        entry = (i+1)*512
        result[entry:entry+4] = b"ENTR"
        result[entry+4:entry+4+len(encoded)] = encoded
        struct.pack_into("<II", result, entry+260, len(result)//512, len(data))
        result.extend(data)
        result.extend(b"\0" * (-len(result) % 512))
    return bytes(result)


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="command", required=True)
    check = sub.add_parser("verify-stock")
    check.add_argument("dump", type=Path)
    pack = sub.add_parser("pack")
    pack.add_argument("--kernel", type=Path, required=True)
    pack.add_argument("--initramfs", type=Path, required=True)
    pack.add_argument("--dtb", type=Path, required=True)
    pack.add_argument("--output", type=Path, required=True)
    pack.add_argument("--stock-resource", type=Path,
                      default=Path(__file__).resolve().parents[1]/"analysis/stock-resource")
    args = p.parse_args()
    if args.command == "verify-stock":
        for name in ("boot.img", "kernel.img", "recovery.img"):
            data = (args.dump/name).read_bytes()
            payload = unpack_krnl(data)
            assert krnl(payload) == data[:len(payload)+12]
            print(f"{name}: Rockchip CRC and byte-for-byte repack OK")
        extracted = Path(__file__).resolve().parents[1]/"analysis/stock-resource"
        repacked = resource((extracted/"rk-kernel.dtb").read_bytes(),
                            [(name, (extracted/name).read_bytes())
                             for name in ("logo.bmp", "logo_kernel.bmp")])
        if repacked != (args.dump/"resource.img").read_bytes()[:len(repacked)]:
            raise ValueError("Resource repack differs from stock")
        print("resource.img: header, table, DTB and logos byte-for-byte repack OK")
        return
    args.output.mkdir(parents=True, exist_ok=True)
    extras = [(name, (args.stock_resource/name).read_bytes())
              for name in ("logo.bmp", "logo_kernel.bmp") if (args.stock_resource/name).exists()]
    if len(extras) != 2:
        raise ValueError("Extract both original boot logos before packing resource.img")
    images = {
        "kernel-mainline.img": (krnl(args.kernel.read_bytes()), 24*1024*1024),
        "boot-diagnostic.img": (krnl(args.initramfs.read_bytes()), 32*1024*1024),
        "resource-mainline.img": (resource(args.dtb.read_bytes(), extras), 16*1024*1024),
    }
    manifest = {}
    for name, (data, limit) in images.items():
        if len(data) > limit:
            raise ValueError(f"{name}: {len(data)} exceeds stock partition {limit}")
        (args.output/name).write_bytes(data)
        manifest[name] = dict(size=len(data), partition_limit=limit,
                              sha256=hashlib.sha256(data).hexdigest())
    (args.output/"images.json").write_text(json.dumps(manifest, indent=2))
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
