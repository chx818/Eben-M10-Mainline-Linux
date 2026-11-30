// SPDX-License-Identifier: GPL-2.0-only
/*
 * E人E本 M10 panel. Timings and DCS sequence recovered from stock running.dtb.
 * Panel silicon/model is not identified. Requires dual Rockchip DSI (4+4 lanes).
 * Experimental: compiled locally, not yet tested on hardware.
 */
#include <linux/delay.h>
#include <linux/gpio/consumer.h>
#include <linux/module.h>
#include <drm/drm_connector.h>
#include <drm/drm_mipi_dsi.h>
#include <drm/drm_modes.h>
#include <drm/drm_panel.h>

struct m10_panel {
	struct drm_panel panel;
	struct mipi_dsi_device *dsi;
	struct gpio_desc *reset, *avdd, *avee;
};

static struct m10_panel *to_m10(struct drm_panel *panel)
{
	return container_of(panel, struct m10_panel, panel);
}

static void m10_power_off(struct m10_panel *p)
{
	gpiod_set_value_cansleep(p->reset, 1);
	gpiod_set_value_cansleep(p->avee, 0);
	usleep_range(2000, 3000);
	gpiod_set_value_cansleep(p->avdd, 0);
}

static int m10_prepare(struct drm_panel *panel)
{
	struct m10_panel *p = to_m10(panel);
	struct mipi_dsi_multi_context ctx = { .dsi = p->dsi };

	gpiod_set_value_cansleep(p->avdd, 1);
	usleep_range(2000, 3000);
	gpiod_set_value_cansleep(p->avee, 1);
	msleep(25);
	gpiod_set_value_cansleep(p->reset, 1);
	msleep(20);
	gpiod_set_value_cansleep(p->reset, 0);
	msleep(30);
	mipi_dsi_dcs_exit_sleep_mode_multi(&ctx);
	mipi_dsi_msleep(&ctx, 120);
	mipi_dsi_dcs_write_seq_multi(&ctx, 0x51, 0xff);
	mipi_dsi_dcs_write_seq_multi(&ctx, 0x55, 0x02);
	mipi_dsi_dcs_write_seq_multi(&ctx, 0x53, 0x2c);
	mipi_dsi_dcs_set_display_on_multi(&ctx);
	mipi_dsi_msleep(&ctx, 120);
	if (ctx.accum_err) {
		m10_power_off(p);
		return ctx.accum_err;
	}
	msleep(20);
	return 0;
}

static int m10_unprepare(struct drm_panel *panel)
{
	struct m10_panel *p = to_m10(panel);
	struct mipi_dsi_multi_context ctx = { .dsi = p->dsi };

	mipi_dsi_dcs_write_seq_multi(&ctx, 0x53, 0x00);
	mipi_dsi_dcs_set_display_off_multi(&ctx);
	mipi_dsi_msleep(&ctx, 120);
	mipi_dsi_dcs_enter_sleep_mode_multi(&ctx);
	mipi_dsi_msleep(&ctx, 152);
	m10_power_off(p);
	msleep(20);
	return ctx.accum_err;
}

static const struct drm_display_mode m10_mode = {
	.clock = 246000,
	.hdisplay = 1536,
	.hsync_start = 1536 + 180,
	.hsync_end = 1536 + 180 + 57,
	.htotal = 1536 + 180 + 57 + 180,
	.vdisplay = 2048,
	.vsync_start = 2048 + 24,
	.vsync_end = 2048 + 24 + 17,
	.vtotal = 2048 + 24 + 17 + 20,
	.flags = DRM_MODE_FLAG_NHSYNC | DRM_MODE_FLAG_NVSYNC,
	.width_mm = 120,
	.height_mm = 160,
};

static int m10_get_modes(struct drm_panel *panel, struct drm_connector *connector)
{
	struct drm_display_mode *mode = drm_mode_duplicate(connector->dev, &m10_mode);

	if (!mode)
		return -ENOMEM;
	mode->type = DRM_MODE_TYPE_DRIVER | DRM_MODE_TYPE_PREFERRED;
	drm_mode_set_name(mode);
	drm_mode_probed_add(connector, mode);
	connector->display_info.width_mm = m10_mode.width_mm;
	connector->display_info.height_mm = m10_mode.height_mm;
	return 1;
}

static const struct drm_panel_funcs m10_funcs = {
	.prepare = m10_prepare,
	.unprepare = m10_unprepare,
	.get_modes = m10_get_modes,
};

static int m10_probe(struct mipi_dsi_device *dsi)
{
	struct device *dev = &dsi->dev;
	struct m10_panel *p;
	int ret;

	p = devm_drm_panel_alloc(dev, struct m10_panel, panel, &m10_funcs,
				DRM_MODE_CONNECTOR_DSI);
	if (IS_ERR(p))
		return PTR_ERR(p);
	p->dsi = dsi;
	p->reset = devm_gpiod_get(dev, "reset", GPIOD_OUT_HIGH);
	if (IS_ERR(p->reset))
		return dev_err_probe(dev, PTR_ERR(p->reset), "reset GPIO\n");
	p->avdd = devm_gpiod_get(dev, "avdden", GPIOD_OUT_LOW);
	if (IS_ERR(p->avdd))
		return dev_err_probe(dev, PTR_ERR(p->avdd), "AVDD GPIO\n");
	p->avee = devm_gpiod_get(dev, "aveeen", GPIOD_OUT_LOW);
	if (IS_ERR(p->avee))
		return dev_err_probe(dev, PTR_ERR(p->avee), "AVEE GPIO\n");
	dsi->lanes = 4; /* dw_mipi_dsi_set_slave() supplies the other four. */
	dsi->format = MIPI_DSI_FMT_RGB888;
	/* Stock EOT_PACKET is positive; modern NO_EOT_PACKET has inverse meaning. */
	dsi->mode_flags = MIPI_DSI_MODE_VIDEO | MIPI_DSI_MODE_VIDEO_BURST |
			  MIPI_DSI_MODE_LPM;
	ret = drm_panel_of_backlight(&p->panel);
	if (ret)
		return dev_err_probe(dev, ret, "backlight\n");
	mipi_dsi_set_drvdata(dsi, p);
	drm_panel_add(&p->panel);
	ret = mipi_dsi_attach(dsi);
	if (ret)
		drm_panel_remove(&p->panel);
	return ret;
}

static void m10_remove(struct mipi_dsi_device *dsi)
{
	struct m10_panel *p = mipi_dsi_get_drvdata(dsi);

	drm_panel_disable(&p->panel);
	drm_panel_unprepare(&p->panel);
	mipi_dsi_detach(dsi);
	drm_panel_remove(&p->panel);
}

static const struct of_device_id m10_of_match[] = {
	{ .compatible = "eben,m10-panel" },
	{}
};
MODULE_DEVICE_TABLE(of, m10_of_match);

static struct mipi_dsi_driver m10_driver = {
	.probe = m10_probe,
	.remove = m10_remove,
	.shutdown = m10_remove,
	.driver = {
		.name = "panel-eben-m10",
		.of_match_table = m10_of_match,
	},
};
module_mipi_dsi_driver(m10_driver);
MODULE_DESCRIPTION("E人E本 M10 1536x2048 dual-DSI panel");
MODULE_LICENSE("GPL");
