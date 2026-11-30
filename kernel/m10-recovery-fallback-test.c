// SPDX-License-Identifier: GPL-2.0-only
/*
 * Isolated M10 RAM experiment. Change only the volatile firmware boot-mode
 * register, after the host has restored and read back the original recovery.
 * No watchdog ownership and no storage access in this module.
 */
#include <linux/module.h>
#include <linux/mfd/syscon.h>
#include <linux/of.h>
#include <linux/of_address.h>
#include <linux/regmap.h>
#include <dt-bindings/soc/rockchip,boot-mode.h>

static bool arm_recovery;
module_param(arm_recovery, bool, 0400);
MODULE_PARM_DESC(arm_recovery, "Explicitly arm volatile recovery fallback in RAM test");

static bool armed;
module_param(armed, bool, 0400);
static unsigned int saved_mode;
module_param(saved_mode, uint, 0400);
static struct regmap *pmugrf_map;

static int __init m10_recovery_fallback_init(void)
{
	struct device_node *root, *mode = NULL, *parent;
	struct resource resource;
	u32 offset, normal, recovery, mask = 0xffffffff;
	unsigned int actual;
	int ret;
	bool experiment;

	if (!of_machine_is_compatible("rockchip,rk3399-m10") || !arm_recovery)
		return -ENODEV;
	root = of_find_node_by_path("/");
	experiment = root && of_property_read_bool(root, "m10-manual-test");
	of_node_put(root);
	if (!experiment)
		return -ENODEV;

	for_each_compatible_node(mode, NULL, "syscon-reboot-mode") {
		parent = of_get_parent(mode);
		ret = of_address_to_resource(parent, 0, &resource);
		if (ret || resource.start != 0xff320000) {
			of_node_put(parent);
			continue;
		}
		ret = of_property_read_u32(mode, "offset", &offset);
		ret |= of_property_read_u32(mode, "mode-normal", &normal);
		ret |= of_property_read_u32(mode, "mode-recovery", &recovery);
		of_property_read_u32(mode, "mask", &mask);
		if (ret || offset != 0x300 || normal != BOOT_NORMAL ||
		    recovery != BOOT_RECOVERY || mask != 0xffffffff) {
			of_node_put(parent);
			of_node_put(mode);
			return -EINVAL;
		}
		pmugrf_map = syscon_node_to_regmap(parent);
		of_node_put(parent);
		of_node_put(mode);
		if (IS_ERR(pmugrf_map))
			return PTR_ERR(pmugrf_map);
		ret = regmap_read(pmugrf_map, offset, &saved_mode);
		if (ret)
			return ret;
		if (saved_mode != BOOT_NORMAL && saved_mode != BOOT_RECOVERY)
			return -EBUSY;
		ret = regmap_write(pmugrf_map, offset, recovery);
		if (ret)
			return ret;
		ret = regmap_read(pmugrf_map, offset, &actual);
		if (ret || actual != BOOT_RECOVERY) {
			regmap_write(pmugrf_map, offset, saved_mode);
			return ret ? ret : -EIO;
		}
		armed = true;
		pr_info("M10 recovery fallback test: volatile 0x%08x -> 0x%08x; no storage writes\n",
			saved_mode, actual);
		return 0;
	}
	return -ENODEV;
}

static void __exit m10_recovery_fallback_exit(void)
{
	unsigned int actual;

	/* Do not overwrite a later explicit loader/normal/recovery request. */
	if (armed && !regmap_read(pmugrf_map, 0x300, &actual) &&
	    actual == BOOT_RECOVERY)
		regmap_write(pmugrf_map, 0x300, saved_mode);
}

module_init(m10_recovery_fallback_init);
module_exit(m10_recovery_fallback_exit);
MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("M10 RAM-only volatile recovery boot-mode fallback experiment");
