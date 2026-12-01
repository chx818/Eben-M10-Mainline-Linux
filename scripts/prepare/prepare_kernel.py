# SPDX-License-Identifier: MIT
#!/usr/bin/env python3
"""Apply checked, idempotent local changes to a fresh upstream kernel tree."""
import argparse
import difflib
import os
import shutil
import subprocess
import sys
from pathlib import Path

p = argparse.ArgumentParser()
p.add_argument("source", type=Path)
args = p.parse_args()
repo = Path(__file__).resolve().parents[2]
root = args.source
subprocess.run([sys.executable, str(repo/"scripts/prepare/prepare_iommu.py"), str(root)], check=True)


def add_once(path, marker, text):
    current = path.read_text()
    if marker not in current:
        path.write_text(current + "\n" + text + "\n")


shutil.copy2(repo/"kernel/panel-eben-m10.c", root/"drivers/gpu/drm/panel/panel-eben-m10.c")
add_once(root/"drivers/gpu/drm/panel/Kconfig", "config DRM_PANEL_EBEN_M10", """
config DRM_PANEL_EBEN_M10
	tristate "Eben M10 dual-DSI panel (experimental)"
	depends on OF && DRM_MIPI_DSI && BACKLIGHT_CLASS_DEVICE
	help
	  Panel wiring and timings recovered from the E人E本 M10 Android DT.
""")
add_once(root/"drivers/gpu/drm/panel/Makefile", "CONFIG_DRM_PANEL_EBEN_M10",
         "obj-$(CONFIG_DRM_PANEL_EBEN_M10) += panel-eben-m10.o")
add_once(root/"sound/soc/rockchip/Kconfig", "config SND_SOC_EBEN_M10", """
config SND_SOC_EBEN_M10
	bool "Eben M10 RT5651 with simple-audio-card"
	depends on SND_SOC && I2C
	select SND_SOC_RT5651
	select SND_SOC_RL6231
	select SND_SIMPLE_CARD
""")
path = root/"drivers/input/touchscreen/wacom_i2c.c"
backup = path.with_suffix(".c.m10-original")
if not backup.exists():
    shutil.copy2(path, backup)
original = backup.read_text()
text = original


def change(old, new):
    global text
    if text.count(old) != 1:
        raise SystemExit(f"Unexpected Wacom source context: {old[:80]!r}")
    text = text.replace(old, new, 1)


change("#include <linux/bits.h>", """#include <linux/bits.h>
#include <linux/delay.h>
#include <linux/gpio/consumer.h>
#include <linux/input/touchscreen.h>
#include <linux/of.h>
#include <linux/property.h>""")
change("\tchar fw_version;", "\tu16 fw_version;")
change("\tu8 data[WACOM_QUERY_SIZE];\n\tbool prox;",
       "\tu8 data[WACOM_QUERY_SIZE];\n\tstruct touchscreen_properties props;\n\tbool prox;")
change("\tif (error < 0)\n\t\tgoto out;", "\tif (error != sizeof(wac_i2c->data))\n\t\tgoto out;")
change("\tinput_report_abs(input, ABS_X, x);\n\tinput_report_abs(input, ABS_Y, y);",
       "\ttouchscreen_report_pos(input, &wac_i2c->props, x, y, false);")
change("\tstruct wacom_features features = { 0 };", "\tstruct wacom_features features = { 0 };\n\tstruct gpio_desc *reset;\n\tu32 width_mm, height_mm;")
change("\terror = wacom_query_device(client, &features);", """
	reset = devm_gpiod_get_optional(dev, "reset", GPIOD_OUT_HIGH);
	if (IS_ERR(reset))
		return dev_err_probe(dev, PTR_ERR(reset), "reset GPIO\\n");
	if (reset) {
		msleep(20);
		gpiod_set_value_cansleep(reset, 0);
		msleep(50);
	}
	error = wacom_query_device(client, &features);""")
change("\tinput_set_drvdata(input, wac_i2c);", """
	/*
	 * This legacy report has axis counts but no physical size. libinput
	 * rejects tablets whose x/y resolution is zero. Board dimensions are
	 * an explicit local OF opt-in, recovered from the original panel DT.
	 */
	touchscreen_parse_properties(input, false, &wac_i2c->props);
	if (!device_property_read_u32(dev, "wacom,physical-width-mm", &width_mm) &&
	    !device_property_read_u32(dev, "wacom,physical-height-mm", &height_mm) &&
	    width_mm > 0 && width_mm <= input_abs_get_max(input, ABS_X) &&
	    height_mm > 0 && height_mm <= input_abs_get_max(input, ABS_Y)) {
		/* Compute from the final portrait axes after inversion/swap. */
		input_abs_set_res(input, ABS_X, DIV_ROUND_CLOSEST(input_abs_get_max(input, ABS_X), width_mm));
		input_abs_set_res(input, ABS_Y, DIV_ROUND_CLOSEST(input_abs_get_max(input, ABS_Y), height_mm));
		__set_bit(INPUT_PROP_DIRECT, input->propbit);
	}

	input_set_drvdata(input, wac_i2c);""")
change("static struct i2c_driver wacom_i2c_driver = {", """static const struct of_device_id wacom_i2c_of_match[] = {
	{ .compatible = "wacom,wac-i2c-emr" },
	{ }
};
MODULE_DEVICE_TABLE(of, wacom_i2c_of_match);

static struct i2c_driver wacom_i2c_driver = {""")
change('\t\t.name\t= "wacom_i2c",',
       '\t\t.name\t= "wacom_i2c",\n\t\t.of_match_table = wacom_i2c_of_match,')
path.write_text(text)
if os.environ.get("M10_SAVE_PATCHES") == "1":
    patch = "".join(difflib.unified_diff(original.splitlines(True), text.splitlines(True),
                    fromfile="a/drivers/input/touchscreen/wacom_i2c.c",
                    tofile="b/drivers/input/touchscreen/wacom_i2c.c"))
    (repo/"kernel/wacom-i2c-m10.patch").write_text(patch)
print("Prepared M10 panel driver and checked Wacom adaptation.")

# FT5822 shares the standard six-byte contact format of the generic FT5x06
# implementation. Stock dmesg reports ID 0x5822 and a ten-contact configuration.
path = root/"drivers/input/touchscreen/edt-ft5x06.c"
backup = path.with_suffix(".c.m10-original")
if not backup.exists():
    shutil.copy2(path, backup)
original = backup.read_text()
old = '\t{ .compatible = "focaltech,ft5426", .data = &edt_ft5506_data },'
new = old + '\n\t{ .compatible = "focaltech,ft5822", .data = &edt_ft5506_data },'
if original.count(old) != 1:
    raise SystemExit("Unexpected EDT FT5x06 match table")
text = original.replace(old, new)
old = "\tedt_ft5x06_ts_set_tdata_parameters(tsdata);"
new = """	/*
	 * The M10's FT5822 reports vendor 0x59, shared with Evervision FT5726.
	 * That vendor value alone selects EV_FT and swaps x/y incorrectly.
	 * The explicit FT5822 compatible takes precedence: standard coordinates.
	 */
	if (of_device_is_compatible(client->dev.of_node, "focaltech,ft5822")) {
		tsdata->version = GENERIC_FT;
		strscpy(tsdata->name, "FocalTech FT5822", sizeof(tsdata->name));
	}

	edt_ft5x06_ts_set_tdata_parameters(tsdata);"""
if text.count(old) != 1:
    raise SystemExit("Unexpected EDT FT5x06 parameter setup context")
text = text.replace(old, new, 1)
if "#include <linux/of.h>" not in text:
    text = text.replace("#include <linux/module.h>",
                        "#include <linux/module.h>\n#include <linux/of.h>", 1)
path.write_text(text)
if os.environ.get("M10_SAVE_PATCHES") == "1":
    (repo/"kernel/ft5822-m10.patch").write_text("".join(difflib.unified_diff(
        original.splitlines(True), text.splitlines(True),
        fromfile="a/drivers/input/touchscreen/edt-ft5x06.c",
        tofile="b/drivers/input/touchscreen/edt-ft5x06.c")))
print("Prepared experimental FT5822 match for the existing FT5x06 driver.")

# Mainline's generic RK818 pre-init forces USB input limit to 2 A and enables
# HDMI 5 V. This tablet has no validated charger driver yet: preserve firmware
# values under an explicit local DT opt-in instead of silently changing them.
path = root/"drivers/mfd/rk8xx-core.c"
backup = path.with_suffix(".c.m10-original")
if not backup.exists():
    shutil.copy2(path, backup)
original = backup.read_text()
old = "\tfor (i = 0; i < nr_pre_init_regs; i++) {\n\t\tret = regmap_update_bits"
new = """	for (i = 0; i < nr_pre_init_regs; i++) {
		if (rk808->variant == RK818_ID &&
		    device_property_read_bool(dev, "rockchip,preserve-boot-charger-settings") &&
		    (pre_init_reg[i].addr == RK818_USB_CTRL_REG ||
		     pre_init_reg[i].addr == RK818_H5V_EN_REG))
			continue;
		ret = regmap_update_bits"""
if original.count(old) != 1:
    raise SystemExit("Unexpected RK8xx pre-init loop")
text = original.replace(old, new)
if "#include <linux/property.h>" not in text:
    text = text.replace("#include <linux/module.h>", "#include <linux/module.h>\n#include <linux/property.h>")
path.write_text(text)
if os.environ.get("M10_SAVE_PATCHES") == "1":
    (repo/"kernel/rk818-preserve-charger-m10.patch").write_text("".join(difflib.unified_diff(
        original.splitlines(True), text.splitlines(True),
        fromfile="a/drivers/mfd/rk8xx-core.c", tofile="b/drivers/mfd/rk8xx-core.c")))
print("Prepared RK818 firmware charger-setting preservation opt-in.")

# A watchdog reset skips the normal reboot notifier. On this old tablet the
# missing normal-mode marker reaches charge-only boot while USB is connected.
# Reuse the existing regmap writer and DT-declared value; no raw MMIO userspace.
path = root/"drivers/power/reset/syscon-reboot-mode.c"
backup = path.with_suffix(".c.m10-original")
if not backup.exists():
    shutil.copy2(path, backup)
original = backup.read_text()
old = "\treturn ret;\n}\n\nstatic const struct of_device_id"
new = """	if (!ret &&
	    of_machine_is_compatible("rockchip,rk3399-m10") &&
	    of_property_read_bool(pdev->dev.of_node, "eben,watchdog-fallback-normal")) {
		u32 normal;

		if (of_property_read_u32(pdev->dev.of_node, "mode-normal", &normal))
			return -EINVAL;
		ret = syscon_reboot_mode_write(&syscon_rbm->reboot, normal);
		if (!ret)
			dev_info(&pdev->dev, "M10 volatile watchdog fallback: normal boot\\\\n");
	}
	return ret;
}

static const struct of_device_id"""
# Keep a C newline escape in the generated source.
new = new.replace('normal boot\\\\n', 'normal boot\\n')
if original.count(old) != 1:
    raise SystemExit("Unexpected syscon reboot mode probe context")
text = original.replace(old, new)
path.write_text(text)
if os.environ.get("M10_SAVE_PATCHES") == "1":
    (repo/"kernel/watchdog-normal-m10.patch").write_text("".join(difflib.unified_diff(
        original.splitlines(True), text.splitlines(True),
        fromfile="a/drivers/power/reset/syscon-reboot-mode.c",
        tofile="b/drivers/power/reset/syscon-reboot-mode.c")))
print("Prepared M10 volatile normal boot marker for watchdog fallback.")

shutil.copy2(repo/"kernel/rk818-usb-monitor.c",
             root/"drivers/power/supply/eben-m10-rk818-monitor.c")
add_once(root/"drivers/power/supply/Kconfig", "config CHARGER_EBEN_M10_MONITOR", """
config CHARGER_EBEN_M10_MONITOR
	tristate "Eben M10 read-only RK818 external USB power monitor"
	depends on I2C && MFD_RK8XX_I2C
	help
	  Report USB input presence without modifying firmware charger settings.
	  This is a local board-specific monitor, not a charging policy driver.
""")
add_once(root/"drivers/power/supply/Makefile", "CONFIG_CHARGER_EBEN_M10_MONITOR",
         "obj-$(CONFIG_CHARGER_EBEN_M10_MONITOR) += eben-m10-rk818-monitor.o")
