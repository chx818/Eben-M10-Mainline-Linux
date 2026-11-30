# 内核目录

这里只放**板级改动**，不包含完整 Linux 源码。构建脚本会下载 Linux 7.3.6，
把本目录的文件和补丁应用到源码树，再用 `config-7.3.6-m10` 编译。

## 文件

| 文件 | 说明 |
|---|---|
| `rk3399-m10.dts` | 基础板级设备树（eMMC、串口、PMIC、按键） |
| `rk3399-m10-full.dts` | 扩展板级设备树（显示、触摸、音频、USB、GPS 等） |
| `rk3399-m10-integrated.dts` | 集成候选，包含 USB-A |
| `rk3399-m10-usba-test.dts` | USB-A Host 实验节点 |
| `rk3399-m10-mobian-gps.dts` | Mobian 交付 DTB：集成 + UART3 + GPS 电源脚 |
| `rk3399-m10-regulators.dtsi` | RK818 稳压器约束 |
| `panel-eben-m10.c` | 双 DSI 面板驱动 |
| `rk818-usb-monitor.c` | 只读 RK818 外部供电/充电类型监视 |
| `m10-boot-fallback.c` | 受限的易失 reboot-mode 控制（首启守护） |
| `m10-mobian-boot-guard.c` | initramfs 首启守护（Mobian 分区版） |
| `m10-gps-power.c` | GPIO4_D5 GPS 电源 helper |
| `legacy-entry.S` | 原厂 U-Boot 到现代 Image 的跳板 |
| `config-7.3.6-m10` | 交付内核完整配置（#14 + 日用存储） |
| `full.config` / `diagnostic.config` | pmOS 阶段的完整/诊断配置片段 |
| `daily-storage.config` | exFAT/NTFS3/FUSE 等增量 |
| `*.patch` | 可审计/复用的上游修改（部分为生成物） |

`phy-rockchip-inno-usb2-charger.c` 是充电通知修复后的完整参考文件；
构建时应用 `0001-phy-rockchip-usb2-publish-completed-charger-notification.patch`。

## 构建

```sh
./scripts/build-kernel.sh
```

构造顺序（全部幂等）：

1. `scripts/prepare/prepare_kernel.py`：面板、Wacom、FT5822、RK818 monitor、
   watchdog normal 标记（内部先跑 `prepare_iommu.py`）。
2. `add_early_trace.py`：可选的早期启动跟踪。
3. `prepare_boot_fallback.py`：受限 reboot-mode 驱动。
4. `prepare_display_swap.py`：双 DSI `data01_swap`。
5. `prepare_rt5651.py`：`LOUT DIFF` 控件。
6. PHY 充电通知补丁。
7. 复制 DTS、注册 DTB、使用 `config-7.3.6-m10` 编译。
   `config-7.3.6-m10` 里已启用 `CONFIG_BT_HCIBTUSB=m`（AIC8800 的蓝牙走标准 btusb）；
   AIC8800 USB 无线网卡驱动是树外模块，由 `scripts/build-aic8800.sh` 单独编译。
8. 生成 `Image.legacy-entry`。

可选：

```sh
M10_ENABLE_HS400=1 M10_ENABLE_A72_1992=1 ./scripts/build-kernel.sh
```

## 许可证

内核补丁/驱动/设备树按文件内 SPDX；多数为 GPL-2.0-only，DT 为
GPL-2.0-only OR MIT。再分发二进制时请提供完整对应源码。
