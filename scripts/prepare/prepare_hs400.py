# SPDX-License-Identifier: MIT
#!/usr/bin/env python3
"""Enable eMMC HS400 Enhanced Strobe in a candidate kernel tree (idempotent).

The stock M10 firmware trains HS400 ES (see the stock DTB / clk_summary). Mainline
defaults to HS200 because the board DTS never opts in. Measured on the tablet:
HS200 155 MB/s read / 93 MB/s write, HS400 ES 223-242 MB/s read / 136-165 MB/s write,
no MMC/EXT4 errors during stress. Kept as an opt-in preparation step so a plain
source tree still builds with the upstream default.
"""
import argparse
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("source", type=Path)
args = parser.parse_args()
path = args.source / "arch/arm64/boot/dts/rockchip/rk3399-m10-full.dts"
text = path.read_text()
block = """
/* HS400 ES: trained by the stock firmware; verified on hardware 2026-11-29. */
&sdhci {
	mmc-hs400-1_8v;
	mmc-hs400-enhanced-strobe;
};
"""
if "mmc-hs400-enhanced-strobe" not in text:
    path.write_text(text.rstrip("\n") + "\n" + block)
    print("Enabled HS400 ES in rk3399-m10-full.dts")
else:
    print("HS400 ES already enabled")
