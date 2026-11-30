# SPDX-License-Identifier: MIT
#!/usr/bin/env python3
"""List requested settings rejected by Kconfig, so missing providers are visible."""
import re
import sys
from pathlib import Path

requested, actual = map(Path, sys.argv[1:3])


def parse(path):
    result = {}
    for line in path.read_text().splitlines():
        match = re.match(r"(CONFIG_[A-Z0-9_]+)=(.*)", line)
        if match:
            result[match.group(1)] = match.group(2)
        else:
            match = re.match(r"# (CONFIG_[A-Z0-9_]+) is not set", line)
            if match:
                result[match.group(1)] = "n"
    return result


req, got = parse(requested), parse(actual)
for key, value in req.items():
    if value != "n" and got.get(key) != value:
        print(f"{key}: requested {value}, actual {got.get(key, 'not defined')}")
