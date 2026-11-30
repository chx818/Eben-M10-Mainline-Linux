# SPDX-License-Identifier: MIT
#!/usr/bin/env python3
"""Check dependencies needed for an observable, RAM-only first boot."""
import sys
from pathlib import Path

text = Path(sys.argv[1]).read_text()
required = (
    "ARM64 ARCH_ROCKCHIP SMP COMMON_CLK_ROCKCHIP CLK_RK3399 "
    "ARM64_ERRATUM_843419 ARM64_ERRATUM_845719 "
    "BLK_DEV_INITRD RD_GZIP BINFMT_ELF BINFMT_SCRIPT "
    "PROC_FS SYSFS DEVTMPFS TMPFS TTY UNIX98_PTYS SERIAL_8250_CONSOLE SERIAL_8250_DW "
    "PINCTRL_ROCKCHIP GPIO_ROCKCHIP I2C_RK3X MFD_RK8XX_I2C REGULATOR_RK808 "
    "MMC_SDHCI_OF_ARASAN PHY_ROCKCHIP_EMMC NET NETDEVICES INET EXTCON "
    "USB_DWC3_GADGET USB_DWC3_OF_SIMPLE PHY_ROCKCHIP_INNO_USB2 "
    "USB_CONFIGFS USB_CONFIGFS_ACM USB_CONFIGFS_RNDIS CONFIGFS_FS CMDLINE_FORCE"
).split()
missing = [name for name in required if f"CONFIG_{name}=y\n" not in text]
if "--full" in sys.argv:
    required_full = (
        "DRM_ROCKCHIP ROCKCHIP_VOP ROCKCHIP_DW_MIPI_DSI DRM_PANEL_EBEN_M10 "
        "DRM_PANFROST BACKLIGHT_PWM PWM_ROCKCHIP TOUCHSCREEN_WACOM_I2C "
        "TOUCHSCREEN_EDT_FT5X06 KEYBOARD_GPIO ROCKCHIP_THERMAL REGULATOR_FAN53555 "
        "SYSCON_REBOOT_MODE SND_SOC_RT5651 SND_SIMPLE_CARD BATTERY_BQ27XXX_I2C "
        "BLK_DEV_LOOP SQUASHFS SQUASHFS_XZ OVERLAY_FS THERMAL_OF CPU_THERMAL "
        "DEVFREQ_THERMAL PL330_DMA FILE_LOCKING MEMFD_CREATE "
        "EXT4_FS_POSIX_ACL TMPFS_POSIX_ACL CGROUP_DEVICE AIO IO_URING RSEQ FB_DEVICE "
        "RTC_INTF_DEV RTC_HCTOSYS"
    ).split()
    missing += [name for name in required_full if f"CONFIG_{name}=y\n" not in text]
if missing:
    raise SystemExit(f"Required built-in kernel options missing: {', '.join(missing)}")
if "regulator_ignore_unused" not in text:
    raise SystemExit("Missing early bring-up regulator preservation option")
print(f"Verified {len(required) + (len(required_full) if '--full' in sys.argv else 0)} required built-in options.")
