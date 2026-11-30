// SPDX-License-Identifier: GPL-2.0-only
/*
 * M10 RK818 external power monitor and BC1.2 extcon input current policy.
 * RK818 VB_MON bit6 PLUG_IN_STS is documented by Rockchip's vendor driver.
 * Preserves safe 450mA limit on USB SDP host connections and unplug, while
 * raising RK818 USB_CTRL_REG (0xA1) input limit on CDP (1.5A) / DCP (2.0A).
 */
#include <linux/delay.h>
#include <linux/extcon.h>
#include <linux/i2c.h>
#include <linux/module.h>
#include <linux/mutex.h>
#include <linux/notifier.h>
#include <linux/of.h>
#include <linux/power_supply.h>
#include <linux/regmap.h>
#include <linux/workqueue.h>

#define M10_RK818_VB_MON 0x21
#define M10_RK818_PLUGGED BIT(6)
#define M10_RK818_USB_CTRL 0xa1
#define M10_RK818_USB_ILIM_MASK 0x0f
#define M10_RK818_ILIM_450MA 0x0
#define M10_RK818_ILIM_1500MA 0x5
#define M10_RK818_ILIM_2000MA 0x7
#define M10_EXTCON_NAME "ff770000.syscon:usb2phy@e450"

static const int m10_ilim_ua[] = {
	450000, 80000, 850000, 1000000,
	1250000, 1500000, 1750000, 2000000,
	2250000, 2500000, 2750000, 3000000,
};

static struct device *m10_pmic;
static struct regmap *m10_map;
static struct power_supply *m10_usb;
static struct extcon_dev *m10_extcon;
static bool m10_extcon_registered;
static int m10_last_online = -1;
static int m10_last_ilim_idx = -1;
static DEFINE_MUTEX(m10_lock);
static void m10_monitor_work(struct work_struct *work);
static DECLARE_DELAYED_WORK(m10_poll, m10_monitor_work);

static int m10_extcon_notify(struct notifier_block *nb, unsigned long event,
			     void *data)
{
	mod_delayed_work(system_wq, &m10_poll, msecs_to_jiffies(50));
	return NOTIFY_OK;
}

static struct notifier_block m10_extcon_nb = {
	.notifier_call = m10_extcon_notify,
};

static int m10_online(void)
{
	unsigned int value;
	int error = regmap_read_bypassed(m10_map, M10_RK818_VB_MON, &value);

	return error ? error : !!(value & M10_RK818_PLUGGED);
}

static int m10_read_ilim_ua(void)
{
	unsigned int value;
	unsigned int idx;
	int error = regmap_read_bypassed(m10_map, M10_RK818_USB_CTRL, &value);

	if (error)
		return error;
	idx = value & M10_RK818_USB_ILIM_MASK;
	return idx < ARRAY_SIZE(m10_ilim_ua) ? m10_ilim_ua[idx] : 450000;
}

static void m10_ensure_extcon(void)
{
	struct extcon_dev *edev;
	int ret;

	if (m10_extcon)
		return;
	edev = extcon_get_extcon_dev(M10_EXTCON_NAME);
	if (IS_ERR_OR_NULL(edev))
		return;
	m10_extcon = edev;
	ret = extcon_register_notifier_all(m10_extcon, &m10_extcon_nb);
	if (!ret)
		m10_extcon_registered = true;
}

static int m10_sync_input_limit(void)
{
	bool dcp, cdp, sdp;
	unsigned int target_idx, cur_val;
	int error;

	m10_ensure_extcon();
	if (!m10_extcon)
		return 0;

	dcp = extcon_get_state(m10_extcon, EXTCON_CHG_USB_DCP) > 0;
	cdp = extcon_get_state(m10_extcon, EXTCON_CHG_USB_CDP) > 0;
	sdp = extcon_get_state(m10_extcon, EXTCON_CHG_USB_SDP) > 0;

	if (dcp)
		target_idx = M10_RK818_ILIM_2000MA;
	else if (cdp)
		target_idx = M10_RK818_ILIM_1500MA;
	else
		target_idx = M10_RK818_ILIM_450MA;

	error = regmap_read_bypassed(m10_map, M10_RK818_USB_CTRL, &cur_val);
	if (error)
		return error;

	if ((cur_val & M10_RK818_USB_ILIM_MASK) != target_idx) {
		error = regmap_write(m10_map, M10_RK818_USB_CTRL,
				     (cur_val & ~M10_RK818_USB_ILIM_MASK) |
				     target_idx);
		if (error)
			return error;
		if ((int)target_idx != m10_last_ilim_idx) {
			pr_info("M10 RK818 USB input limit -> %d uA (DCP=%d CDP=%d SDP=%d)\n",
				m10_ilim_ua[target_idx], dcp, cdp, sdp);
			m10_last_ilim_idx = target_idx;
		}
		return 1;
	}
	m10_last_ilim_idx = target_idx;
	return 0;
}

static int m10_get_property(struct power_supply *psy,
			   enum power_supply_property property,
			   union power_supply_propval *value)
{
	int val;

	switch (property) {
	case POWER_SUPPLY_PROP_ONLINE:
		val = m10_online();
		if (val < 0)
			return val;
		value->intval = val;
		return 0;
	case POWER_SUPPLY_PROP_INPUT_CURRENT_LIMIT:
		val = m10_read_ilim_ua();
		if (val < 0)
			return val;
		value->intval = val;
		return 0;
	default:
		return -EINVAL;
	}
}

static enum power_supply_property m10_properties[] = {
	POWER_SUPPLY_PROP_ONLINE,
	POWER_SUPPLY_PROP_INPUT_CURRENT_LIMIT,
};

static const struct power_supply_desc m10_usb_desc = {
	.name = "m10-usb-power",
	.type = POWER_SUPPLY_TYPE_USB,
	.properties = m10_properties,
	.num_properties = ARRAY_SIZE(m10_properties),
	.get_property = m10_get_property,
};

static void m10_monitor_work(struct work_struct *work)
{
	int online;
	int lim_changed;
	bool notify = false;

	mutex_lock(&m10_lock);
	online = m10_online();
	lim_changed = m10_sync_input_limit();
	if (online >= 0 && online != m10_last_online) {
		m10_last_online = online;
		notify = true;
	}
	if (lim_changed > 0)
		notify = true;
	mutex_unlock(&m10_lock);

	if (notify && m10_usb)
		power_supply_changed(m10_usb);
	schedule_delayed_work(&m10_poll, msecs_to_jiffies(5000));
}

static int __init m10_monitor_init(void)
{
	struct power_supply_config config = {};
	int error;

	if (!of_machine_is_compatible("rockchip,rk3399-m10"))
		return -ENODEV;
	m10_pmic = bus_find_device_by_name(&i2c_bus_type, NULL, "0-001c");
	if (!m10_pmic)
		return -ENODEV;
	if (!of_device_is_compatible(m10_pmic->of_node, "rockchip,rk818")) {
		error = -ENODEV;
		goto release;
	}
	m10_map = dev_get_regmap(m10_pmic, NULL);
	if (!m10_map) {
		error = -ENODEV;
		goto release;
	}
	error = m10_online();
	if (error < 0)
		goto release;
	m10_last_online = error;
	mutex_lock(&m10_lock);
	m10_sync_input_limit();
	mutex_unlock(&m10_lock);
	m10_usb = power_supply_register(m10_pmic, &m10_usb_desc, &config);
	if (IS_ERR(m10_usb)) {
		error = PTR_ERR(m10_usb);
		goto unregister_extcon;
	}
	schedule_delayed_work(&m10_poll, msecs_to_jiffies(5000));
	pr_info("M10 RK818 USB power monitor registered; online=%d ilim_idx=%d\n",
		m10_last_online, m10_last_ilim_idx);
	return 0;
unregister_extcon:
	if (m10_extcon_registered)
		extcon_unregister_notifier_all(m10_extcon, &m10_extcon_nb);
release:
	put_device(m10_pmic);
	return error;
}

static void __exit m10_monitor_exit(void)
{
	if (m10_extcon_registered)
		extcon_unregister_notifier_all(m10_extcon, &m10_extcon_nb);
	cancel_delayed_work_sync(&m10_poll);
	power_supply_unregister(m10_usb);
	put_device(m10_pmic);
}

module_init(m10_monitor_init);
module_exit(m10_monitor_exit);
MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("Eben M10 RK818 USB power monitor and extcon input current policy");
