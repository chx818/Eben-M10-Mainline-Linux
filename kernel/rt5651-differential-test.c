// SPDX-License-Identifier: GPL-2.0-only
/*
 * M10 RAM-only test: restore the stock LOUT differential setting through the
 * bound codec's regmap, preserving its cache and every unrelated register bit.
 */
#include <linux/device.h>
#include <linux/i2c.h>
#include <linux/module.h>
#include <linux/of.h>
#include <sound/soc.h>

static struct device *codec_device;
static struct snd_soc_component *codec;
static unsigned int saved_bit;

static int __init m10_diff_init(void)
{
	struct device_node *root;
	const char *marker;
	unsigned int value;
	int ret;

	if (!of_machine_is_compatible("rockchip,rk3399-m10"))
		return -ENODEV;
	root = of_find_node_by_path("/");
	ret = of_property_read_string(root, "m10-manual-test", &marker);
	if (!ret && strcmp(marker, "bounded-audio-and-rear-preview"))
		ret = -ENODEV;
	of_node_put(root);
	if (ret)
		return ret;
	codec_device = bus_find_device_by_name(&i2c_bus_type, NULL, "1-001a");
	if (!codec_device)
		return -ENODEV;
	codec = snd_soc_lookup_component(codec_device, NULL);
	if (!codec || !codec_device->driver ||
	    strcmp(codec_device->driver->name, "rt5651") ||
	    !of_device_is_compatible(codec_device->of_node, "realtek,rt5651")) {
		put_device(codec_device);
		codec_device = NULL;
		return -ENODEV;
	}
	/* RT5651_LOUT_CTRL2 / RT5651_EN_DFO from the in-tree rt5651.h. */
	value = snd_soc_component_read(codec, 0x05);
	if (value > 0xffff) {
		put_device(codec_device);
		codec_device = NULL;
		return -EIO;
	}
	saved_bit = value & BIT(15);
	ret = snd_soc_component_update_bits(codec, 0x05, BIT(15), BIT(15));
	if (ret < 0) {
		put_device(codec_device);
		codec_device = NULL;
		return ret;
	}
	pr_info("M10 RT5651 RAM test: stock LOUT differential enabled, old=%#x\n",
		saved_bit);
	return 0;
}

static void __exit m10_diff_exit(void)
{
	if (codec_device) {
		snd_soc_component_update_bits(codec, 0x05, BIT(15), saved_bit);
		put_device(codec_device);
	}
}

module_init(m10_diff_init);
module_exit(m10_diff_exit);
MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("M10 RAM-only stock RT5651 LOUT differential restoration");
