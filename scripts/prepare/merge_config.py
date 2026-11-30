# SPDX-License-Identifier: MIT
#!/usr/bin/env python3
import re
import sys
from pathlib import Path

settings = {}
for name in sys.argv[1:-1]:
    for line in Path(name).read_text().splitlines():
        match = re.match(r"(?:# )?(CONFIG_[A-Z0-9_]+)(?:=| is not set)", line)
        if match:
            settings[match.group(1)] = line
Path(sys.argv[-1]).write_text("\n".join(settings.values())+"\n")
