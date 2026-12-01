# SPDX-License-Identifier: MIT
#!/usr/bin/env python3
"""Local M10-only tracing in the reserved stock pmsg buffer, gated by Kconfig."""
import argparse
import difflib
import os
from pathlib import Path

repo = Path(__file__).resolve().parents[2]
p = argparse.ArgumentParser()
p.add_argument("source", type=Path)
args = p.parse_args()
root = args.source
path = root/"lib/Kconfig.debug"
text = path.read_text()
if "config M10_EARLY_TRACE" not in text:
    path.write_text(text + """
config M10_EARLY_TRACE
	bool "M10 local early boot tracing (reserved stock pmsg memory)"
	depends on ARM64
	help
	  Local debugging for the Eben M10 only. Uses 0x1ff000 inside the
	  original reserved ramoops pmsg buffer, never a storage partition.
""")
path = root/"arch/arm64/kernel/head.S"
backup = path.with_suffix(".S.m10-original")
if not backup.exists():
    backup.write_bytes(path.read_bytes())
original = backup.read_text()
macro = """
	/* Local M10 debug hook: physical entry markers before enabling the MMU. */
	.macro m10_early_stage, number
#ifdef CONFIG_M10_EARLY_TRACE
	mov	x15, #0x001f0000
	add	x15, x15, #0xf000
	mov	x16, #\\number
	str	x16, [x15, #8]
	dc	cvac, x15
	dsb	sy
#endif
	.endm

"""
text = original
replacements = [
    ("SYM_CODE_START(primary_entry)\n", macro+"SYM_CODE_START(primary_entry)\n\tm10_early_stage 4\n"),
    ("\tbl\trecord_mmu_state\n", "\tbl\trecord_mmu_state\n\tm10_early_stage 5\n"),
    ("\tbl\tpreserve_boot_args\n", "\tbl\tpreserve_boot_args\n\tm10_early_stage 6\n"),
    ("\tbl\t__pi_create_init_idmap\n", "\tbl\t__pi_create_init_idmap\n\tm10_early_stage 7\n"),
    ("\tmov\tx20, x0\n", "\tmov\tx20, x0\n\tm10_early_stage 8\n"),
    ("\tb\t__primary_switch\n", "\tm10_early_stage 9\n\tb\t__primary_switch\n"),
]
for old, new in replacements:
    if text.count(old) != 1:
        raise SystemExit(f"Unexpected head.S context: {old!r}")
    text = text.replace(old, new, 1)
path.write_text(text)
if os.environ.get("M10_SAVE_PATCHES") == "1":
    (repo/"kernel/m10-early-trace.patch").write_text("".join(difflib.unified_diff(
        original.splitlines(True), text.splitlines(True),
        fromfile="a/arch/arm64/kernel/head.S", tofile="b/arch/arm64/kernel/head.S")))
print("Prepared M10-only pre-MMU trace stages 4 through 9.")
