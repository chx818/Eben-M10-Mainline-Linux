# AIC8800D80 USB Wi-Fi + Bluetooth driver (vendor source)

Vendor driver for the AICSemi AIC8800D80 USB combo used as the M10 tablet's
internal wireless module (USB IDs 5721 loader -> 8d80 firmware load -> 8d81
Wi-Fi + Bluetooth).

- Upstream source: https://github.com/shenmintao/aic8800d80 , branch
  `legacy-mcu1` (GPL-2.0, see LICENSE).
- The M10 module reports `chip_id=7, chip_mcu_id=1`. Only the `legacy-mcu1`
  firmware/profile uploads completely on that MCU revision (the main branch's
  SDK V5 FMAC image overruns the upload window and its Bluetooth path stays
  unusable).
- Modules: `aic_load_fw.ko` (loader), `aic8800_fdrv.ko` (cfg80211 fullmac),
  `aic_zlp_quirk.ko` (ACL ZLP quirk for the standard `btusb`).
- Firmware: generic `aic8800` and `aic8800D80` (SDK V3 legacy profile) only.
- Local patch: `aic8800_fdrv/rwnx_wakelock.c` compiles the wakeup-source glue
  away when the kernel has no CONFIG_PM_SLEEP (the M10 kernel keeps system
  suspend disabled). Marked in the file.

Build: `./scripts/build-aic8800.sh`; the rootfs build installs the modules in
`lib/modules/7.3.6-m10/extra/`, the firmware in `usr/lib/firmware/`, and the
udev rule that ejects the AIC loader volume so the chip switches to Wi-Fi.
