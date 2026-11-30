// SPDX-License-Identifier: GPL-2.0-only
/* RAM diagnostic: hold only the codec's declared MCLK through the clock API. */
#include <linux/clk.h>
#include <linux/device.h>
#include <linux/i2c.h>
#include <linux/module.h>
#include <linux/of.h>

static struct clk *mclk;
static struct device *codec;

static int __init m10_clock_init(void)
{
	struct device_node *root;
	const char *marker;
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
	codec = bus_find_device_by_name(&i2c_bus_type, NULL, "1-001a");
	if (!codec)
		return -ENODEV;
	if (!of_device_is_compatible(codec->of_node, "realtek,rt5651")) {
		ret = -ENODEV;
		goto put_device;
	}
	mclk = clk_get(codec, "mclk");
	if (IS_ERR(mclk)) {
		ret = PTR_ERR(mclk);
		mclk = NULL;
		goto put_device;
	}
	ret = clk_prepare_enable(mclk);
	if (ret) {
		clk_put(mclk);
		mclk = NULL;
		goto put_device;
	}
	pr_info("M10 RAM audio: declared codec MCLK enabled at %lu Hz\n",
		clk_get_rate(mclk));
	return 0;
put_device:
	put_device(codec);
	codec = NULL;
	return ret;
}

static void __exit m10_clock_exit(void)
{
	if (mclk) {
		clk_disable_unprepare(mclk);
		clk_put(mclk);
	}
	if (codec)
		put_device(codec);
}

module_init(m10_clock_init);
module_exit(m10_clock_exit);
MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("M10 RAM-only codec MCLK enable test");
