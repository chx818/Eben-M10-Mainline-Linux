# 文档索引

> 注：早期开发记录里提到的部分临时脚本（`tools/build_daily_storage*.py`、
> 相机/显示实验脚本等）没有随公开仓库提供；当前构建、刷机和验证需要的
> 脚本都在 `scripts/` 与 `tools/` 中。

本目录保留移植过程中的设计、实测与失败记录。**它们不是营销材料**：
“已验证”只代表当时的硬件/构建组合，内核或发行版升级后需要重新验收。

## 阅读顺序

1. [INSTALL.zh-CN.md](INSTALL.zh-CN.md) — 安装、迁移、磁盘/构建环境现状。
2. [BUILD-ENV.zh-CN.md](BUILD-ENV.zh-CN.md) — 从源码重建内核的完整步骤。
3. [ADAPTATION-TODO.zh-CN.md](ADAPTATION-TODO.zh-CN.md) — 已完成/未完成清单与优先级。
4. [KERNEL-TESTS.zh-CN.md](KERNEL-TESTS.zh-CN.md) — 内核实验、补丁顺序、实机数据。
5. [PERFORMANCE.zh-CN.md](PERFORMANCE.zh-CN.md) — 帧率、CPU/GPU/DDR、输入法。
6. [MOBILE-POWER.zh-CN.md](MOBILE-POWER.zh-CN.md) — 电源域、休眠边界与风险。
7. [USB-DATA-RECONNECT.zh-CN.md](USB-DATA-RECONNECT.zh-CN.md) — USB gadget 与网络拔插。
8. [GPS-MOBIAN.zh-CN.md](GPS-MOBIAN.zh-CN.md) / [GNSS-LNA-ASSIST.zh-CN.md](GNSS-LNA-ASSIST.zh-CN.md) — GPS 接线、gpsd、按需供电、A-GNSS 调查。
9. [FILESYSTEMS.zh-CN.md](FILESYSTEMS.zh-CN.md) — exFAT/NTFS3/FUSE。
10. [CHARGING-HOTPLUG.zh-CN.md](CHARGING-HOTPLUG.zh-CN.md) — 墙充 2 A 修复。
11. [IMAGE-AUDIT.zh-CN.md](IMAGE-AUDIT.zh-CN.md) — 交付镜像逐项核对。
12. [刷写与恢复.zh-CN.md](刷写与恢复.zh-CN.md) — 分区、刷写、失败恢复（部分为 pmOS 阶段记录）。
13. [FIRSTBOOT-RECOVERY.zh-CN.md](FIRSTBOOT-RECOVERY.zh-CN.md) — 首启守护设计（部分为 pmOS 阶段记录）。
14. [DISPLAY-LATE-K7.zh-CN.md](DISPLAY-LATE-K7.zh-CN.md) / [DISPLAY-USB-FAULT.zh-CN.md](DISPLAY-USB-FAULT.zh-CN.md) — 双 DSI 显示调试。
15. [USB-ISOLATION.zh-CN.md](USB-ISOLATION.zh-CN.md) / [USB-OTG.zh-CN.md](USB-OTG.zh-CN.md) — USB 隔离与 OTG 实验。
16. [CAMERA-ACCEPTANCE.zh-CN.md](CAMERA-ACCEPTANCE.zh-CN.md) / [CAMERA-EXPERIMENT.zh-CN.md](CAMERA-EXPERIMENT.zh-CN.md) / [CAMERA-EXPOSURE-FOCUS.zh-CN.md](CAMERA-EXPOSURE-FOCUS.zh-CN.md) — 相机实验边界。
17. [MANUAL-ACCEPTANCE.zh-CN.md](MANUAL-ACCEPTANCE.zh-CN.md) — 人工验收清单。
18. [AIC8800.zh-CN.md](AIC8800.zh-CN.md) — 外接 AIC8800D80 USB Wi-Fi/蓝牙网卡驱动、固件与验证。
19. [RELEASE.md](RELEASE.md) — 维护者发布/上传 Release 的流程（不是刷机步骤）。
20. [PUBLISHING.md](PUBLISHING.md) — 从私有工作区到公开 GitHub 仓库的完整清单。

`archive/` 是早期 postmarketOS 阶段（2026-11-25 ～ 2026-11-28）的记录，
保留用于追溯，不再更新。

postmarketOS 的可构建设备包/内核包和安装说明在
[../pmos/README.md](../pmos/README.md)。

## 路径约定

- 文档中的 `$M10_BUILD_DIR`、`$M10_KERNEL_OUT`、`$M10_DIST` 是构建变量，
  定义见根 README。
- 文档中的 `analysis/`、`artifacts/`、`live/`、`backups/` 是**开发工作区
  的本地证据目录**，不随源码仓库发布；源码包里保留的是可复现的配置、
  补丁和脚本。
- 文档中的 `M10_HOST` 是平板地址；默认 USB RNDIS 为 `172.16.42.1`，
  局域网地址由使用者自己设置。
- 早期文档里的 `m10-mainline/`、`m10-mobian/` 指开发时的两个工作目录；
  本仓库已合并为 `kernel/`、`overlay/`、`tools/` 等。

## 语言

文档以中文为主；代码注释和 README 的英文摘要便于上游/国际读者检索。
欢迎把关键文档翻译成英文后提交 PR。
