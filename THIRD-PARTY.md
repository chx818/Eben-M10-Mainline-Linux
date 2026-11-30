# 第三方组件与来源

| 组件 | 位置 | 许可 / 来源 |
|---|---|---|
| Linux 7.3.6 | 构建时下载，不随仓库分发 | GPL-2.0-only，<https://kernel.org/> |
| Alpine BusyBox 1.37.0 (aarch64 static) | `initramfs/busybox` | GPL-2.0，<https://busybox.net/downloads/busybox-1.37.0.tar.bz2> |
| Ralink RT2870 固件 | `firmware/rt2870.bin` | linux-firmware `LICENCE.ralink-firmware`，允许随驱动再分发，禁止逆向 |
| Mobian 13 Rockchip Phosh 镜像 | 构建时从 images.mobian.org 下载 | 由 Mobian/Debian 各包许可组成；镜像内保留版权文件 |
| AIC8800D80 USB Wi-Fi/蓝牙网卡驱动（外接网卡） | `drivers/aic8800/` | GPL-2.0；来自 https://github.com/shenmintao/aic8800d80 的 `legacy-mcu1` 分支（适用于 chip_mcu_id=1 的模块），`rwnx_wakelock.c` 有一处本机补丁（无 PM_SLEEP 时编译掉唤醒源代码） |
| AIC8800 固件 (`fw/aic8800`, `fw/aic8800D80`) | `drivers/aic8800/fw/` | 随上述驱动仓库分发；仅包含内置模块使用的两套固件 |
| `android_boot_image.py` | `tools/` | 本项目原创，MIT |
| `rockchip_images.py` | `tools/` | 本项目原创（Rockchip KRNL/RSCE 格式实现），MIT |
| Phosh / Phoc / Phrog / GNOME / Panfrost / Mesa / PipeWire | 仅作为 rootfs 依赖 | 各自上游许可；不随源码仓库分发 |
| `rt5651`、`wacom_i2c`、`edt-ft5x06`、`rockchip-iommu`、`rockchip-drm` 等 | 内核补丁/驱动 | 沿用 Linux 上游文件的 GPL-2.0 许可 |

## 未随仓库分发的内容

- Eben M10 原厂 Android 镜像（`system.img`、`boot.img`、`recovery.img`、
  `uboot.img`、`trust.img`、`resource.img`、`kernel.img`）与 `system_firmware/`。
  这些是厂商材料，仅用于本地逆向和回滚，不应公开再分发。
- 原厂 DTB/内核转储、Wacom/摄像头/PMIC 的厂商二进制。
- 开发过程中的 LLM 会话记录、设备日志、SSH 密钥、Wi-Fi 配置和位置缓存。

## 商标声明

“E人E本 / ErenEben / Eben” 是其权利人的商标；“Mobian”“Debian”“postmarketOS”
“Phosh”“GNOME” 等同样属于各自项目。本项目与上述厂商/项目没有隶属或背书关系，
名称仅用于说明适配对象。
