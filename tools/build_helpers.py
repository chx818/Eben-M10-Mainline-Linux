#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Compile the small static board helpers used by boot and rootfs images.

Outputs (under $M10_BUILD_DIR/bin):
    m10-boot-guard   first-boot confirmation/watchdog guard (initramfs)
    m10-reboot-mode  writable reboot-mode selection for the guard
    m10-gps-power    GPIO4_D5 GPS power helper (rootfs)
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from m10_common import BUILD, REPO, cross_tool, run

JOBS = [
    ("m10-boot-guard", "kernel/m10-mobian-boot-guard.c", ["-Wall", "-Wextra", "-Werror"]),
    ("m10-reboot-mode", "tools/reboot_mode.c", ["-Wall", "-Wextra"]),
    ("m10-gps-power", "kernel/m10-gps-power.c", ["-Wall", "-Wextra"]),
]


def compile_helpers(out: Path) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    manifest = {}
    for name, relative, warnings in JOBS:
        source = REPO / relative
        target = out / name
        run([cross_tool("gcc"), "-Os", "-static", *warnings, str(source), "-o", str(target)])
        target.chmod(0o755)
        manifest[name] = {
            "source": relative,
            "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
            "binary_sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
            "size": target.stat().st_size,
        }
    (out / "helpers.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=BUILD / "bin")
    args = parser.parse_args()
    manifest = compile_helpers(args.output.expanduser().resolve())
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
