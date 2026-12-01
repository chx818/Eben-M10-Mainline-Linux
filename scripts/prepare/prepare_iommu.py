# SPDX-License-Identifier: MIT
#!/usr/bin/env python3
"""Apply the M10 opt-in, one-shot stale firmware MMU-fault reset."""
import argparse
import difflib
import os
import shutil
from pathlib import Path

p = argparse.ArgumentParser()
p.add_argument("source", type=Path)
args = p.parse_args()
repo = Path(__file__).resolve().parents[2]
path = args.source / "drivers/iommu/rockchip-iommu.c"
backup = path.with_suffix(".c.m10-original")
if not backup.exists():
    shutil.copy2(path, backup)
original = backup.read_text()
text = original


def change(old, new):
    global text
    if text.count(old) != 1:
        raise SystemExit(f"Unexpected IOMMU source context: {old[:100]!r}")
    text = text.replace(old, new, 1)


change("#include <linux/init.h>", "#include <linux/init.h>\n#include <linux/kernel.h>")
change("\tbool reset_disabled;", "\tbool reset_disabled;\n\tbool reset_stale_boot_fault;")
change("static int rk_iommu_enable_stall(struct rk_iommu *iommu)",
       "static int rk_iommu_force_reset(struct rk_iommu *iommu);\n\n"
       "static int rk_iommu_enable_stall(struct rk_iommu *iommu)")
change("""\tif (rk_iommu_is_stall_active(iommu))
\t\treturn 0;
""", """\t/*
\t * M10 firmware leaves VOPB idle but page-faulted. PAGE_FAULT_DONE alone
\t * does not release this hardware state (observed status 0x4b).
\t * Keep the opt-in through early display handover, and only reset when
\t * every bank is idle. It expires before normal userspace/runtime use.
\t */
\tif (system_state >= SYSTEM_RUNNING)
\t\tiommu->reset_stale_boot_fault = false;
\tif (iommu->reset_stale_boot_fault) {
\t\tbool idle = true, fault = false;

\t\tfor (i = 0; i < iommu->num_mmu; i++) {
\t\t\tu32 status = rk_iommu_read(iommu->bases[i], RK_MMU_STATUS);

\t\t\tdev_info(iommu->dev, "M10: initial MMU bank %d status %#x\\n", i, status);
\t\t\tidle &= !!(status & RK_MMU_STATUS_IDLE);
\t\t\tfault |= !!(status & RK_MMU_STATUS_PAGE_FAULT_ACTIVE);
\t\t}
\t\tif (idle && fault && !iommu->reset_disabled) {
\t\t\tiommu->reset_stale_boot_fault = false;
\t\t\tdev_info(iommu->dev, "M10: resetting idle stale firmware MMU fault\\n");
\t\t\tret = rk_iommu_force_reset(iommu);
\t\t\tif (ret)
\t\t\t\treturn ret;
\t\t}
\t}

\tif (rk_iommu_is_stall_active(iommu))
\t\treturn 0;
""")
change("""\tiommu->reset_disabled = device_property_read_bool(dev,
\t\t\t\t\t"rockchip,disable-mmu-reset");""",
       """\tiommu->reset_disabled = device_property_read_bool(dev,
\t\t\t\t\t"rockchip,disable-mmu-reset");
\tiommu->reset_stale_boot_fault = device_property_read_bool(dev,
\t\t\t\t\t"eben,reset-stale-boot-fault");""")
path.write_text(text)
if os.environ.get("M10_SAVE_PATCHES") == "1":
    patch = "".join(difflib.unified_diff(original.splitlines(True), text.splitlines(True),
                                       fromfile="a/drivers/iommu/rockchip-iommu.c",
                                       tofile="b/drivers/iommu/rockchip-iommu.c"))
    (repo / "kernel/iommu-m10-boot-fault.patch").write_text(patch)
print("Prepared opt-in M10 one-shot firmware IOMMU fault reset.")
