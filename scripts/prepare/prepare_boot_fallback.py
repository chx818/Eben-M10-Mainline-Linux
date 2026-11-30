# SPDX-License-Identifier: MIT
#!/usr/bin/env python3
"""Add the restricted M10 reboot-mode control to an isolated candidate build."""
import argparse
import shutil
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("source", type=Path)
args = parser.parse_args()
repo = Path(__file__).resolve().parents[2]
root = args.source / "drivers/power/reset"
shutil.copy2(repo / "kernel/m10-boot-fallback.c", root / "m10-boot-fallback.c")
makefile = root / "Makefile"
if "CONFIG_EBEN_M10_BOOT_FALLBACK" not in makefile.read_text():
    with makefile.open("a") as stream:
        stream.write("\nobj-$(CONFIG_EBEN_M10_BOOT_FALLBACK) += m10-boot-fallback.o\n")
kconfig = root / "Kconfig"
if "config EBEN_M10_BOOT_FALLBACK" not in kconfig.read_text():
    with kconfig.open("a") as stream:
        stream.write("""
config EBEN_M10_BOOT_FALLBACK
\tbool "ErenEben M10 restricted volatile recovery fallback control"
\tdepends on OF && SYSCON_REBOOT_MODE
\thelp
\t  Expose only normal/recovery selection for the M10 first-boot guard.
\t  The SoC, physical register and DT-declared values are checked at probe.
""")
print("Prepared restricted M10 boot-mode control; existing configs are unchanged.")
