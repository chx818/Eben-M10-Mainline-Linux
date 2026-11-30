#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Add the stock A72 1.992 GHz operating point (stock PVTM max-bin voltage).

The stock Android DTB lists opp-1992000000 at 1.30 V (worst leakage bin); mainline's
rk3399.dtsi stops at 1.8 GHz / 1.2 V. This adds the missing stock parity point as an
opt-in preparation step, so a plain tree keeps the upstream table.
"""
import argparse
from pathlib import Path

p = argparse.ArgumentParser()
p.add_argument("source", type=Path)
args = p.parse_args()
path = args.source / "arch/arm64/boot/dts/rockchip/rk3399-m10-full.dts"
text = path.read_text()
block = """
/* Stock A72 parity: vendor table has 1992 MHz at 1.30 V (worst-bin voltage). */
&cluster1_opp {
	opp1992 {
		opp-hz = /bits/ 64 <1992000000>;
		opp-microvolt = <1300000 1300000 1300000>;
		clock-latency-ns = <40000>;
	};
};
"""
if "opp1992" not in text:
    path.write_text(text.rstrip("\n") + "\n" + block)
    print("Added A72 1992 MHz OPP")
else:
    print("A72 1992 MHz OPP already present")

