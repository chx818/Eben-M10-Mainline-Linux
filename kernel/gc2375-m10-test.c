// SPDX-License-Identifier: GPL-2.0
/*
 * RAM-only fixed-mode M10 front camera experiment for current V4L2 APIs.
 * Register sequence: Rockchip GC2375H driver, Copyright (C) 2020 Rockchip.
 * This board's GC2375/H compatibility is experimental, not a generic binding.
 * No OTP, fuse, firmware, calibration, autofocus or persistent writes.
 */
#include <linux/clk.h>
#include <linux/delay.h>
#include <linux/i2c.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/pm_runtime.h>
#include <linux/regulator/consumer.h>
#include <media/v4l2-async.h>
#include <media/v4l2-ctrls.h>
#include <media/v4l2-device.h>
#include <media/v4l2-fwnode.h>
#include <media/v4l2-subdev.h>

struct gc_reg { u8 address; u8 value; };
#include "gc2375-m10-regs.h"

struct m10_gc {
	struct i2c_client *client;
	struct clk *clock;
	struct regulator *power;
	struct v4l2_subdev sd;
	struct media_pad pad;
	struct v4l2_ctrl_handler controls;
	struct mutex lock;
	bool streaming;
};
static const s64 gc_link_frequencies[] = {338000000};

static inline struct m10_gc *to_gc(struct v4l2_subdev *sd)
{
	return container_of(sd, struct m10_gc, sd);
}

static int gc_write(struct m10_gc *gc, u8 address, u8 value)
{
	u8 data[] = {address, value};
	int result = i2c_master_send(gc->client, data, sizeof(data));

	return result == sizeof(data) ? 0 : result < 0 ? result : -EIO;
}

static int gc_read(struct m10_gc *gc, u8 address)
{
	u8 value;
	struct i2c_msg messages[] = {
		{ .addr = gc->client->addr, .len = 1, .buf = &address },
		{ .addr = gc->client->addr, .flags = I2C_M_RD, .len = 1, .buf = &value },
	};
	int result = i2c_transfer(gc->client->adapter, messages, 2);

	return result == 2 ? value : result < 0 ? result : -EIO;
}

static int gc_power_on(struct device *dev)
{
	struct m10_gc *gc = to_gc(dev_get_drvdata(dev));
	int ret = regulator_enable(gc->power);

	if (ret)
		return ret;
	ret = clk_prepare_enable(gc->clock);
	if (ret) {
		regulator_disable(gc->power);
		return ret;
	}
	usleep_range(10000, 12000);
	return 0;
}

static int gc_power_off(struct device *dev)
{
	struct m10_gc *gc = to_gc(dev_get_drvdata(dev));

	clk_disable_unprepare(gc->clock);
	regulator_disable(gc->power);
	return 0;
}

static void gc_format(struct v4l2_mbus_framefmt *fmt)
{
	*fmt = (struct v4l2_mbus_framefmt) {
		.width = 1600, .height = 1200,
		.code = MEDIA_BUS_FMT_SRGGB10_1X10, .field = V4L2_FIELD_NONE,
		.colorspace = V4L2_COLORSPACE_RAW,
		.quantization = V4L2_QUANTIZATION_FULL_RANGE,
	};
}

static int gc_init_state(struct v4l2_subdev *sd, struct v4l2_subdev_state *state)
{
	gc_format(v4l2_subdev_state_get_format(state, 0));
	return 0;
}

static int gc_set_format(struct v4l2_subdev *sd, struct v4l2_subdev_state *state,
			 struct v4l2_subdev_format *format)
{
	if (format->pad)
		return -EINVAL;
	gc_format(&format->format);
	*v4l2_subdev_state_get_format(state, 0) = format->format;
	return 0;
}

static int gc_enum_code(struct v4l2_subdev *sd, struct v4l2_subdev_state *state,
		       struct v4l2_subdev_mbus_code_enum *code)
{
	if (code->index || code->pad)
		return -EINVAL;
	code->code = MEDIA_BUS_FMT_SRGGB10_1X10;
	return 0;
}

static int gc_enum_size(struct v4l2_subdev *sd, struct v4l2_subdev_state *state,
		       struct v4l2_subdev_frame_size_enum *size)
{
	if (size->index || size->pad || size->code != MEDIA_BUS_FMT_SRGGB10_1X10)
		return -EINVAL;
	size->min_width = size->max_width = 1600;
	size->min_height = size->max_height = 1200;
	return 0;
}

static int gc_stream(struct v4l2_subdev *sd, int enable)
{
	struct m10_gc *gc = to_gc(sd);
	int ret = 0;
	unsigned int i;

	mutex_lock(&gc->lock);
	if (gc->streaming == !!enable)
		goto done;
	if (enable) {
		ret = pm_runtime_resume_and_get(&gc->client->dev);
		if (ret < 0)
			goto done;
		for (i = 0; i < ARRAY_SIZE(gc2375_setup); i++) {
			ret = gc_write(gc, gc2375_setup[i].address, gc2375_setup[i].value);
			if (ret)
				break;
		}
		if (!ret)
			ret = gc_write(gc, 0xfe, 0);
		if (!ret)
			ret = gc_write(gc, 0xef, 0x90);
		if (ret) {
			pm_runtime_put(&gc->client->dev);
			goto done;
		}
	} else {
		ret = gc_write(gc, 0xfe, 0);
		if (!ret)
			ret = gc_write(gc, 0xef, 0);
		pm_runtime_put(&gc->client->dev);
	}
	gc->streaming = !!enable;
done:
	mutex_unlock(&gc->lock);
	return ret;
}

static const struct v4l2_subdev_internal_ops gc_internal = { .init_state = gc_init_state };
static const struct v4l2_subdev_video_ops gc_video = { .s_stream = gc_stream };
static const struct v4l2_subdev_pad_ops gc_pad = {
	.enum_mbus_code = gc_enum_code, .enum_frame_size = gc_enum_size,
	.get_fmt = v4l2_subdev_get_fmt, .set_fmt = gc_set_format,
};
static const struct v4l2_subdev_ops gc_ops = { .video = &gc_video, .pad = &gc_pad };

static int gc_probe(struct i2c_client *client)
{
	struct device *dev = &client->dev;
	struct m10_gc *gc;
	struct v4l2_ctrl *control;
	struct fwnode_handle *endpoint;
	struct v4l2_fwnode_endpoint ep = { .bus_type = V4L2_MBUS_CSI2_DPHY };
	int ret, high, low;

	if (!of_machine_is_compatible("rockchip,rk3399-m10"))
		return -ENODEV;
	gc = devm_kzalloc(dev, sizeof(*gc), GFP_KERNEL);
	if (!gc)
		return -ENOMEM;
	gc->client = client;
	gc->clock = devm_clk_get(dev, NULL);
	if (IS_ERR(gc->clock))
		return dev_err_probe(dev, PTR_ERR(gc->clock), "camera clock\n");
	if (clk_get_rate(gc->clock) != 24000000)
		return dev_err_probe(dev, -EINVAL, "requires exactly 24MHz clock\n");
	gc->power = devm_regulator_get(dev, "camera");
	if (IS_ERR(gc->power))
		return dev_err_probe(dev, PTR_ERR(gc->power), "board power enable\n");
	endpoint = fwnode_graph_get_next_endpoint(dev_fwnode(dev), NULL);
	if (!endpoint)
		return -EINVAL;
	ret = v4l2_fwnode_endpoint_parse(endpoint, &ep);
	fwnode_handle_put(endpoint);
	if (ret || ep.bus.mipi_csi2.num_data_lanes != 1)
		return -EINVAL;
	mutex_init(&gc->lock);
	v4l2_i2c_subdev_init(&gc->sd, client, &gc_ops);
	gc->sd.internal_ops = &gc_internal;
	gc->sd.flags |= V4L2_SUBDEV_FL_HAS_DEVNODE;
	gc->sd.entity.function = MEDIA_ENT_F_CAM_SENSOR;
	gc->pad.flags = MEDIA_PAD_FL_SOURCE;
	v4l2_ctrl_handler_init(&gc->controls, 2);
	control = v4l2_ctrl_new_int_menu(&gc->controls, NULL, V4L2_CID_LINK_FREQ,
					0, 0, gc_link_frequencies);
	if (control)
		control->flags |= V4L2_CTRL_FLAG_READ_ONLY;
	v4l2_ctrl_new_std(&gc->controls, NULL, V4L2_CID_PIXEL_RATE,
			 67600000, 67600000, 1, 67600000);
	gc->sd.ctrl_handler = &gc->controls;
	ret = gc->controls.error;
	if (ret)
		goto free_controls;
	ret = media_entity_pads_init(&gc->sd.entity, 1, &gc->pad);
	if (ret)
		goto free_controls;
	ret = v4l2_subdev_init_finalize(&gc->sd);
	if (ret)
		goto cleanup_entity;
	ret = gc_power_on(dev);
	if (ret)
		goto cleanup_state;
	high = gc_read(gc, 0xf0);
	low = gc_read(gc, 0xf1);
	dev_info(dev, "M10 GC2375 chip ID read: %02x %02x (expected 23 75)\n", high, low);
	if (high != 0x23 || low != 0x75) {
		ret = -ENODEV;
		goto power_down;
	}
	pm_runtime_set_active(dev);
	pm_runtime_enable(dev);
	pm_runtime_get_noresume(dev);
	ret = v4l2_async_register_subdev_sensor(&gc->sd);
	if (ret) {
		pm_runtime_put_noidle(dev);
		pm_runtime_disable(dev);
		goto power_down;
	}
	pm_runtime_put(dev);
	dev_info(dev, "RAM-only fixed-mode GC2375 experiment registered\n");
	return 0;
power_down:
	gc_power_off(dev);
cleanup_state:
	v4l2_subdev_cleanup(&gc->sd);
cleanup_entity:
	media_entity_cleanup(&gc->sd.entity);
free_controls:
	v4l2_ctrl_handler_free(&gc->controls);
	mutex_destroy(&gc->lock);
	return ret;
}

static void gc_remove(struct i2c_client *client)
{
	struct m10_gc *gc = to_gc(i2c_get_clientdata(client));

	v4l2_async_unregister_subdev(&gc->sd);
	pm_runtime_disable(&client->dev);
	if (!pm_runtime_status_suspended(&client->dev))
		gc_power_off(&client->dev);
	pm_runtime_set_suspended(&client->dev);
	v4l2_subdev_cleanup(&gc->sd);
	media_entity_cleanup(&gc->sd.entity);
	v4l2_ctrl_handler_free(&gc->controls);
	mutex_destroy(&gc->lock);
}

static const struct of_device_id gc_match[] = {
	{ .compatible = "eben,m10-gc2375-test" }, {}
};
MODULE_DEVICE_TABLE(of, gc_match);
static const struct dev_pm_ops gc_pm = {
	SET_RUNTIME_PM_OPS(gc_power_off, gc_power_on, NULL)
};
static struct i2c_driver gc_driver = {
	.driver = { .name = "m10-gc2375-test", .of_match_table = gc_match, .pm = &gc_pm },
	.probe = gc_probe, .remove = gc_remove,
};
module_i2c_driver(gc_driver);
MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("M10 GC2375 RAM-only fixed-mode sensor experiment");
