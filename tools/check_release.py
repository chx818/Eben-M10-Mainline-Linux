#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Pre-publication checks for the release tree.

Scans every text file for credentials, private host paths, MAC addresses and
stray database/session artefacts.  Exits non-zero when anything suspicious is
found so the check can gate a push.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

PATTERNS = [
    ("private key", re.compile(r"BEGIN (?:OPENSSH|RSA|EC|DSA|PGP) PRIVATE KEY")),
    ("password literal", re.compile("147" + "147")),
    ("credential file", re.compile(r"LOGIN\.private|\.private\.log|authorized_keys")),
    ("home path", re.compile(r"C:\\Users\\[^\\\s]+|/home/chx" + "8\\d+")),
    ("workspace path", re.compile(r"/mnt/[cf]/m10_dump|[A-Z]:\\m10_dump")),
    ("mac address", re.compile(r"\b(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}\b")),
    ("wifi ssid", re.compile(r"\bssid\s*=", re.IGNORECASE)),
    ("private IP", re.compile(r"\b192\.168\.\d+\.\d+\b")),
]

TEXT_SUFFIXES = {
    ".md", ".txt", ".py", ".sh", ".bat", ".ps1", ".yml", ".yaml",
    ".c", ".h", ".dts", ".dtsi", ".config", ".json", ".toml",
    ".service", ".socket", ".conf", ".rules", ".network",
    ".gitignore", ".gitattributes", ".patch", ".S",
}
SKIP_DIRS = {".git", "__pycache__", "dist", "build"}


def files(root: Path):
    for path in root.rglob("*"):
        if not path.is_file() or any(part in SKIP_DIRS for part in path.parts):
            continue
        if path.suffix.lower() in TEXT_SUFFIXES or path.name in {".gitignore", ".gitattributes"}:
            yield path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", nargs="?", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--allow", action="append", default=[], help="path substring to skip")
    args = parser.parse_args()
    root = args.root.expanduser().resolve()
    findings = 0
    for path in files(root):
        if path.resolve() == Path(__file__).resolve():
            continue
        relative = str(path.relative_to(root))
        if any(allow in relative for allow in args.allow):
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        # Vendor Wi-Fi driver sources legitimately contain SSID/MAC literals
        # (debug strings like "ssid =" and all-zero placeholder MACs). They
        # are still scanned for keys, credentials and private paths.
        normalized = relative.replace("\\", "/")
        vendor_driver = normalized.startswith("drivers/aic8800/")
        for lineno, line in enumerate(text.splitlines(), 1):
            for label, pattern in PATTERNS:
                if vendor_driver and label in ("wifi ssid", "mac address"):
                    continue
                match = pattern.search(line)
                if match:
                    findings += 1
                    print(f"{relative}:{lineno}: {label}: {match.group(0)}")
    if findings:
        print(f"\n{findings} finding(s); review before publication.", file=sys.stderr)
        raise SystemExit(1)
    print(f"OK: no known secrets or private paths under {root}")


if __name__ == "__main__":
    main()
