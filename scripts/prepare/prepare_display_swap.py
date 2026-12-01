# SPDX-License-Identifier: MIT
#!/usr/bin/env python3
"""Apply the M10-only, hardware-verified VOP dual-DSI swap quirk."""
import argparse
import difflib
import os
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("source", type=Path)
args = parser.parse_args()
repo = Path(__file__).resolve().parents[2]
base = args.source / "drivers/gpu/drm/rockchip"
changes = {
    "rockchip_drm_vop.h": (
        "\tstruct vop_reg mipi_dual_channel_en;\n",
        "\tstruct vop_reg mipi_dual_channel_en;\n"
        "\tstruct vop_reg mipi_data01_swap;\n",
    ),
    "rockchip_vop_reg.c": (
        "\t.mipi_dual_channel_en = VOP_REG(RK3399_SYS_CTRL, 0x1, 3),\n",
        "\t.mipi_dual_channel_en = VOP_REG(RK3399_SYS_CTRL, 0x1, 3),\n"
        "\t.mipi_data01_swap = VOP_REG(RK3399_SYS_CTRL, 0x1, 17),\n",
    ),
    "rockchip_drm_vop.c": (
        "\t\tVOP_REG_SET(vop, output, mipi_dual_channel_en,\n"
        "\t\t\t    !!(s->output_flags & ROCKCHIP_OUTPUT_DSI_DUAL));\n",
        "\t\tVOP_REG_SET(vop, output, mipi_dual_channel_en,\n"
        "\t\t\t    !!(s->output_flags & ROCKCHIP_OUTPUT_DSI_DUAL));\n"
        "\t\t/* M10 panel wiring: preserve ordering on every modeset. */\n"
        "\t\tif (of_property_read_bool(vop->dev->of_node,\n"
        '\t\t\t\t\t  "eben,dsi-data01-swap"))\n'
        "\t\t\tVOP_REG_SET(vop, output, mipi_data01_swap,\n"
        "\t\t\t\t    !!(s->output_flags & ROCKCHIP_OUTPUT_DSI_DUAL));\n",
    ),
}
diff = []
for name, (old, new) in changes.items():
    path = base / name
    text = path.read_text()
    if new in text:
        original = text.replace(new, old, 1)
        patched = text
    else:
        if text.count(old) != 1:
            raise SystemExit("Unexpected VOP source context: " + name)
        original = text
        patched = text.replace(old, new, 1)
        path.write_text(patched)
    rel = "drivers/gpu/drm/rockchip/" + name
    diff.extend(difflib.unified_diff(
        original.splitlines(True), patched.splitlines(True),
        fromfile="a/" + rel, tofile="b/" + rel))
if os.environ.get("M10_SAVE_PATCHES") == "1":
    patch = repo / "kernel/m10-vop-data-swap.patch"
    patch.write_text("".join(diff))
print("Prepared M10 opt-in VOP data swap.")
