// SPDX-License-Identifier: GPL-2.0-only
/* Restricted root-only control of the M10's volatile firmware reboot mode. */
#include <linux/module.h>
#include <linux/mfd/syscon.h>
#include <linux/mutex.h>
#include <linux/of.h>
#include <linux/of_address.h>
#include <linux/platform_device.h>
#include <linux/regmap.h>
#include <dt-bindings/soc/rockchip,boot-mode.h>

struct m10_fallback {
	struct regmap *map;
	struct mutex lock;
	u32 offset;
};

static ssize_t mode_show(struct device *dev, struct device_attribute *attr,
			 char *buf)
{
	struct m10_fallback *fb = dev_get_drvdata(dev);
	unsigned int value;
	int ret = regmap_read(fb->map, fb->offset, &value);

	if (ret)
		return ret;
	return sysfs_emit(buf, "0x%08x\n", value);
}

static ssize_t mode_store(struct device *dev, struct device_attribute *attr,
			  const char *buf, size_t count)
{
	struct m10_fallback *fb = dev_get_drvdata(dev);
	unsigned int value, actual;
	int ret;

	if (sysfs_streq(buf, "normal"))
		value = BOOT_NORMAL;
	else if (sysfs_streq(buf, "recovery"))
		value = BOOT_RECOVERY;
	else
		return -EINVAL;
	mutex_lock(&fb->lock);
	ret = regmap_write(fb->map, fb->offset, value);
	if (!ret) {
		ret = regmap_read(fb->map, fb->offset, &actual);
		if (!ret && actual != value)
			ret = -EIO;
	}
	mutex_unlock(&fb->lock);
	return ret ? ret : count;
}
static DEVICE_ATTR_RW(mode);

static struct attribute *m10_attrs[] = { &dev_attr_mode.attr, NULL };
ATTRIBUTE_GROUPS(m10);

static int m10_fallback_probe(struct platform_device *pdev)
{
	struct m10_fallback *fb;
	struct device_node *node, *parent;
	struct resource resource;
	u32 offset, normal, recovery, mask;
	int ret;

	if (!of_machine_is_compatible("rockchip,rk3399-m10"))
		return -ENODEV;
	fb = devm_kzalloc(&pdev->dev, sizeof(*fb), GFP_KERNEL);
	if (!fb)
		return -ENOMEM;
	for_each_compatible_node(node, NULL, "syscon-reboot-mode") {
		parent = of_get_parent(node);
		ret = of_address_to_resource(parent, 0, &resource);
		if (ret || resource.start != 0xff320000) {
			of_node_put(parent);
			continue;
		}
		mask = 0xffffffff;
		ret = of_property_read_u32(node, "offset", &offset);
		ret |= of_property_read_u32(node, "mode-normal", &normal);
		ret |= of_property_read_u32(node, "mode-recovery", &recovery);
		of_property_read_u32(node, "mask", &mask);
		if (ret || offset != 0x300 || mask != 0xffffffff ||
		    normal != BOOT_NORMAL || recovery != BOOT_RECOVERY) {
			of_node_put(parent);
			of_node_put(node);
			return -EINVAL;
		}
		fb->map = syscon_node_to_regmap(parent);
		of_node_put(parent);
		of_node_put(node);
		if (IS_ERR(fb->map))
			return PTR_ERR(fb->map);
		fb->offset = offset;
		mutex_init(&fb->lock);
		platform_set_drvdata(pdev, fb);
		dev_info(&pdev->dev, "validated volatile M10 boot-mode control; no storage writes\n");
		return 0;
	}
	return -ENODEV;
}

static const struct of_device_id m10_fallback_match[] = {
	{ .compatible = "eben,m10-boot-fallback" }, { }
};
MODULE_DEVICE_TABLE(of, m10_fallback_match);
static struct platform_driver m10_fallback_driver = {
	.probe = m10_fallback_probe,
	.driver = {
		.name = "m10-boot-fallback",
		.of_match_table = m10_fallback_match,
		.dev_groups = m10_groups,
	},
};
module_platform_driver(m10_fallback_driver);
MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("M10 restricted volatile recovery fallback control");
