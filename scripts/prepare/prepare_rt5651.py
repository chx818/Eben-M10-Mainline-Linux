# SPDX-License-Identifier: MIT
#!/usr/bin/env python3
"""Restore the stock RT5651 LOUT differential switch to a fresh kernel tree.

The delivered M10 kernel exposes 'LOUT DIFF Switch'; the Mobian mixer script sets the
shorter historical alias 'LOUT DIFF'. Both map to RT5651_LOUT_CTRL2 bit 15 and are
restored here so either name works. Idempotent.
"""
import argparse
import difflib
import os
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("source", type=Path)
args = parser.parse_args()
repo = Path(__file__).resolve().parents[2]
path = args.source / "sound/soc/codecs/rt5651.c"
text = path.read_text()
marker = "\t/* OUTPUT Control */\n"
assert text.count(marker) == 1, "unexpected RT5651 output-control context"
lines = [
    '\tSOC_SINGLE("LOUT DIFF Switch", RT5651_LOUT_CTRL2, 15, 1, 0),\n',
    '\tSOC_SINGLE("LOUT DIFF", RT5651_LOUT_CTRL2, 15, 1, 0),\n',
]
added = []
for line in lines:
    if line not in text:
        added.append(line)
if added:
    original = text
    text = text.replace(marker, marker + "".join(added), 1)
    path.write_text(text)
    if os.environ.get("M10_SAVE_PATCHES") == "1":
        patch = "".join(difflib.unified_diff(
            original.splitlines(True), text.splitlines(True),
            fromfile="a/sound/soc/codecs/rt5651.c",
            tofile="b/sound/soc/codecs/rt5651.c"))
        (repo / "kernel/rt5651-lout-diff.patch").write_text(patch)
    print("Prepared RT5651 LOUT DIFF controls")
else:
    print("RT5651 LOUT DIFF controls already present")
