# 许可范围

本仓库是一个混合作品，按文件分别授权：

- **本项目的原创工具、构建脚本、overlay 配置和文档**：MIT，见 `MIT.txt`。
- **内核补丁、设备树、板级驱动**：这些文件带有各自的 SPDX 标识。多数为
  `GPL-2.0-only`；设备树为 `GPL-2.0-only OR MIT`；`phy-rockchip-inno-usb2-charger.c`
  沿用上游文件的 `GPL-2.0-or-later`。GPL-2.0 全文见 `GPL-2.0.txt`。
- **Linux 内核本身**：GPL-2.0-only。本仓库只包含板级改动，完整源码从
  kernel.org 获取（版本和校验值见 `tools/fetch_linux.py` / `README.md`）。
- **BusyBox 1.37.0 静态二进制**（`initramfs/busybox`）：GPL-2.0，源码见
  <https://busybox.net/downloads/busybox-1.37.0.tar.bz2>。
- **`firmware/rt2870.bin`**：来自 linux-firmware 的 Ralink/MediaTek 固件，
  按 linux-firmware 中 `LICENCE.ralink-firmware` 允许随内核/驱动再分发；
  不得逆向工程。见 `THIRD-PARTY.md`。
- **Mobian/Debian 包**：不随本源码仓库分发。如果发布构建出的 rootfs 镜像，
  必须保留镜像内各包 `/usr/share/doc/*/copyright` 与 Debian 的许可信息。
- **文档与截图**：除特别注明外按 MIT 提供；截图中的桌面环境/图标仍属于其
  各自上游项目（Phosh、GNOME 等）。

如果你再分发内核二进制、boot.img 或 rootfs 镜像，请同时提供本仓库和
对应版本的完整 Linux 源码、配置、补丁与构建说明，以满足 GPL 的对应源码要求。
