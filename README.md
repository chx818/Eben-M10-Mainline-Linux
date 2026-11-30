# E人E本 M10 的 Linux 移植（Mobian / postmarketOS）

把一台 RK3399 安卓平板（E人E本 M10 / ErenEben M10）从原厂 Android 7.0
迁到 Linux 7.3.6 主线内核。主用户空间是 **Mobian 13 Phosh**；另附早期的
**postmarketOS/Phosh** 移植，作为备选和回退链。

这是一个实验性移植，不是 Mobian 官方设备支持，也没有进入 Linux 上游。
原厂 U-Boot、trust 和 recovery 保持不动；内核/boot 镜像写入 `boot`，
Mobian 根文件系统写入 `userdata`，postmarketOS 根文件系统写入 `system`。

![Mobian running on the M10](docs/images/m10-screen.png)

## 适合谁

- 有一台 E人E本 M10，愿意备份、刷机和排错。
- 需要 Linux 桌面、Wacom 手写、2K 屏、USB-A Host 或 GPS。
- 能接受实验性系统：相机、内置无线和深睡尚未完成。

不适合作为唯一工作机，也不适合期待“下载即用、无需命令行”的场景。

## 已实现

| 功能 | 状态 | 说明 |
|---|---|---|
| 显示 | 可用 | 双 DSI 1536×2048，246 MHz，冷启动正常 |
| 触摸 / Wacom | 可用 | FT5822 + 4096 级压感；旋转方向可复测 |
| GPU | 可用 | Panfrost 硬件加速 |
| 扬声器 / 耳机 | 部分 | 外放可用，偶发“啪”声；耳机和麦克风未完整验收 |
| USB-A Host | 可用 | USB 网卡、键鼠、U 盘；未做长时间压力测试 |
| USB RNDIS/ACM + SSH | 部分 | 可用；拔插后偶发需要重新枚举 |
| 墙充 | 部分 | DCP 2 A 修复已验证；充满截止、温控、SDP/CDP 未完成 |
| GPS | 可用 | UART3 + gpsd/GeoClue 按需供电，室外 3D 定位约 1 m |
| 存储 | 可用 | exFAT、NTFS3、FUSE、HID/UAS |
| 性能 | 部分 | `m10-perf-tune`；cpuidle、HS400、1.992 GHz 为可选实验 |
| 内置 Wi-Fi / 蓝牙 | 未知 | 尚未确认硬件是否实装；需要无线时可用下面的 USB 网卡 |
| USB 无线网卡（AIC8800D80） | 可用（实验） | 外接 USB Wi-Fi + 蓝牙二合一网卡（a69c:5721/a69c:8d80/a69c:8d81、368b:8d81）；树外驱动与 legacy-mcu1 固件随镜像，插上后自动从 U 盘模式切到 Wi-Fi/BT 模式；蓝牙默认 discoverable/pairable |
| 相机 | 实验 | IMX258/GC2375 仅有采集实验，3A/对焦/应用未交付 |
| 深睡 / suspend | 未启用 | 交付内核未开 `CONFIG_SUSPEND` / `CONFIG_CPU_IDLE` |
| 电量计 | 未校准 | 显示值为 UI 估计，未与原始电量计或 Android 同刻读数比对 |
| 视频硬解 | 实验 | `rkvdec` 仅在测试内核验证，网页视频走软解 |

网络 A-GPS/SUPL 星历未实现；普通 GPS 定位不依赖它。

## 两种用户空间

| | Mobian 13 Phosh | postmarketOS/Phosh |
|---|---|---|
| 根分区 | `userdata`（约 54.8 GiB） | `system`（3 GiB） |
| 内核 | 7.3.6-m10，当前源码树 | 7.3.6-m10 #24，设备包 r9 |
| GPS 用户空间 | gpsd/GeoClue 已预配置 | UART 可用，gpsd 需手动安装 |
| 定位 | 主推 | 早期备选/回退链 |

postmarketOS 的设备包和内核包在 `pmos/`，可以放入 pmaports 构建；其镜像
同样通过 Releases 分发（若提供）。

## 下载镜像

镜像不放进 Git 仓库：rootfs 约 1.8 GB，boot 约 24 MB。发布版本放在本仓库
的 **Releases** 页面：

**https://github.com/&lt;owner&gt;/eben-m10-linux/releases**

> 维护者首次发布时把 `<owner>`/仓库名替换成实际地址（步骤见 [docs/PUBLISHING.md](docs/PUBLISHING.md)）。
> 如果 Releases 尚未提供，可以按“从源码构建”自行生成。

需要下载的文件：

| 文件 | 用途 |
|---|---|
| `mobian-m10-boot.img` | 内核 + DTB + initramfs，写入 boot |
| `mobian-m10-rootfs.img.gz` | Mobian 根文件系统（含 AIC8800 USB 网卡固件与驱动），写入 userdata |
| `boot-manifest.json` | boot 的内核/DTB/ramdisk/哈希 |
| `rootfs-manifest.json` | rootfs 的来源、配置、哈希 |
| `SHA256SUMS`（或 `SHA256SUMS.boot` / `SHA256SUMS.rootfs`） | 校验 |

校验：

```sh
sha256sum -c SHA256SUMS.boot
sha256sum -c SHA256SUMS.rootfs
```

> 如果从 Git 克隆源码构建，Windows 下提交的脚本可能没有可执行位；
> 遇到 `Permission denied` 时用 `sh scripts/build-kernel.sh` 这样的形式运行。

## 刷机前准备

分区布局（512 字节扇区）：

| 分区 | 起始 LBA | 扇区数 | 用途 |
|---|---:|---:|---|
| boot | 122880 | 65536 | 内核 + initramfs |
| userdata | 7144512 | 114998208 | Mobian 根文件系统 |
| system | 811008 | 6291456 | postmarketOS 根文件系统 |
| recovery | 188416 | 131072 | 原厂 recovery，保留 |

刷机前必须备份原厂 `boot`、`recovery`、`system` 和 `userdata`。不要写
U-Boot、trust、misc 或 resource。分区位置写错会导致设备无法启动。

需要：

- 原厂 recovery 可进入（关机，按住音量上，连接 USB）。
- 电脑安装 `adb` 和 Python 3。
- 电量充足，USB 线支持数据传输。
- 已下载并校验上述镜像。

## 刷入 Mobian（推荐）

### 方式 A：从原厂 recovery 直接安装

适用于原厂 Android 系统仍在、能进入 recovery 的设备。

```sh
# 进入原厂 recovery 后：
python3 tools/install_from_recovery.py \
  --boot dist/mobian-m10-boot.img \
  --rootfs dist/mobian-m10-rootfs.img.gz
```

预检通过后执行：

```sh
python3 tools/install_from_recovery.py \
  --boot dist/mobian-m10-boot.img \
  --rootfs dist/mobian-m10-rootfs.img.gz \
  --write --accept-data-loss
```

脚本行为：

- 校验板型、原厂 recovery、`boot`/`userdata` 的起始 LBA 和长度。
- 把当前 32 MiB boot 备份到 `dist/stock-backup/boot-before.img`。
- 先写 userdata（8 GiB），最后写 boot；rootfs 失败时 Android boot 不动。
- 每 8 MiB 写入后立即读回比较；失败会停止。
- 不写 recovery、U-Boot、trust、misc、system。

8 GiB 传输在 USB 2.0 下较慢（可能 1 小时量级）。首次建议先跑预检，确认
后再加 `--write`。如果镜像目录没有 `rootfs-manifest.json`，加
`--rootfs-size 8589934592` 指定未压缩大小。

恢复原厂 boot：

```sh
python3 tools/install_from_recovery.py --restore-boot --write
```

### 方式 B：从已有 postmarketOS 迁移

适用于已经运行本项目 postmarketOS 的设备：

```sh
export M10_HOST=172.16.42.1 M10_USER=m10 M10_PASSWORD='<password>'
export M10_DIST="$PWD/dist"
export M10_BACKUP_DIR="$HOME/m10-build/pmos-backup"

python3 tools/migration/install_mobian.py root
python3 tools/migration/install_mobian.py boot
```

需要本地有完整的 pmOS boot/system 回滚备份。没有备份时，两条命令都加
`--allow-reflash-rollback`，回滚方式改为重刷 postmarketOS。

### 方式 C：先 postmarketOS，再 Mobian（备选）

当方式 A 的 8 GiB 直写不适用时使用。两级迁移对应两个根分区：
postmarketOS 在 `system`，Mobian 在 `userdata`。

第一步，从原厂 recovery 写 postmarketOS：

```sh
python3 tools/migration/install_pmos_from_android.py \
  --boot android-postmarketos-device.img \
  --system pmos-eben-m10-rootfs.img \
  --system-backup stock-system.img \
  --write --accept-data-loss
```

需要 postmarketOS 的 boot/rootfs 镜像和完整 3 GiB 原厂 `system` 备份。
pmOS 镜像通过 Releases 分发，不随源码仓库提交。脚本会先把当前 boot 备份到
`dist/stock-backup/boot-before-pmos.img`。

第二步，启动 postmarketOS 后按方式 B 迁移到 Mobian。

## 首次启动

1. 连接 USB 或网线，等待 Phosh 桌面。
2. USB 网络：平板 `172.16.42.1`，电脑 `172.16.42.2`；SSH 用户 `m10`。
3. 在 900 秒内确认首启守护：

   ```sh
   sudo /usr/sbin/m10-boot-guard confirm "$(cat /etc/eben-m10-build-id)"
   ```

   成功会输出 `OK confirmed; watchdog inactive; normal fallback`。
4. 首次登录会要求修改初始密码。
5. 首次启动会把 8 GiB 根文件系统扩到整个 userdata
   （`m10-growfs.service`）。如果失败：

   ```sh
   sudo resize2fs /dev/mmcblk0p15
   ```

未确认时，守护会写入易失 recovery 标记并回到原厂 recovery；彻底关机再
开机可清除该标记。

## 更新内核

在运行中的 Mobian 上通过 SSH 更新 boot：

```sh
export M10_HOST=172.16.42.1 M10_USER=m10 M10_PASSWORD='<password>'
python3 tools/flash_boot.py --image dist/mobian-m10-boot.img
python3 tools/flash_boot.py --image dist/mobian-m10-boot.img --write --reboot
```

脚本会校验板型和 boot 分区，备份当前 boot 到
`/var/lib/m10-backups/flash-boot/`，上传并校验 SHA256，`dd` 后读回比较。
新内核必须配套 `/lib/modules/7.3.6-m10`；完整 rootfs 构建会自动安装。

## 救砖与回滚

- **能启动**：用 `tools/flash_boot.py` 写回备份，或从
  `/var/lib/m10-backups/` 恢复。
- **不能启动**：原厂 recovery 仍保留；在 recovery 中按 **by-name** 写回
  boot/system 备份。recovery 的分区编号与 Android/主线不同，不能照抄
  `mmcblk0p6`。
- **Rockchip download**（关机同时按两个音量键插 USB）是底层兜底；只写
  自己的备份，不写通用整盘镜像。
- `apply update from adb` 只接受 OTA 包，不能 sideload raw rootfs。

## 从源码构建

### 环境

Debian 13 x86_64/aarch64，或支持 loop 设备的 WSL2：

```sh
sudo apt install build-essential gcc-aarch64-linux-gnu bison flex \
  libssl-dev libelf-dev bc dwarves device-tree-compiler cpio gzip \
  xz-utils python3 python3-paramiko python3-serial e2fsprogs qemu-user-static
```

x86_64 构建 arm64 rootfs 还需要 binfmt：

```sh
sudo apt install qemu-user-static binfmt-support
ls /proc/sys/fs/binfmt_misc/qemu-aarch64
```

### 构建

```sh
python3 tools/fetch_official.py   # 下载并校验官方 Mobian Rockchip 镜像
./scripts/build-kernel.sh         # 下载/校验 Linux 7.3.6，应用板级补丁
./scripts/build-boot.sh           # 编译 helper，打包 Android boot
M10_PASSWORD='<password>' ./scripts/build-rootfs.sh
```

`build-rootfs.sh` 会顺带编译并安装外接 AIC8800 USB 无线网卡驱动
（见 [docs/AIC8800.zh-CN.md](docs/AIC8800.zh-CN.md)）；不需要时用 `M10_ENABLE_AIC8800=0` 关闭。

构建需要访问 GitHub / Debian / Mobian 镜像时，通过环境变量传入代理：

```sh
export http_proxy=http://127.0.0.1:7890 https_proxy=$http_proxy
export M10_APT_PROXY=$http_proxy   # 传给 chroot 里的 apt
```

产物在 `dist/`：

```text
mobian-m10-boot.img / .img.gz
mobian-m10-rootfs.img.gz
boot-manifest.json
rootfs-manifest.json
SHA256SUMS.boot / SHA256SUMS.rootfs
Image / Image.legacy-entry / rk3399-m10-mobian-gps.dtb / config-7.3.6-m10
```

### 构建变量

| 变量 | 默认值 | 用途 |
|---|---|---|
| `M10_BUILD_DIR` | `~/m10-build` | 构建根目录 |
| `M10_KERNEL_SRC` | `$M10_BUILD_DIR/linux-7.3.6` | 内核源码 |
| `M10_KERNEL_OUT` | `$M10_BUILD_DIR/kernel-out` | 内核输出 |
| `M10_DIST` | `./dist` | 镜像/清单输出 |
| `M10_DOWNLOADS` | `$M10_BUILD_DIR/downloads` | 下载缓存 |
| `M10_CROSS_COMPILE` | `aarch64-linux-gnu-` | 交叉前缀 |
| `M10_JOBS` | `nproc` | 并行数 |
| `M10_ENABLE_HS400` | `0` | 启用 eMMC HS400 ES |
| `M10_ENABLE_A72_1992` | `0` | 启用 A72 1.992 GHz OPP |
| `M10_BUSYBOX` | `initramfs/busybox` | 替换静态 busybox |
| `M10_LINUX_TARBALL` | 未设置 | 离线内核 tar.xz |

内核构建会依次应用 `scripts/prepare/` 下的板级修改、复制 DTS、编译
`Image` / `dtbs` / 模块，并生成原厂 U-Boot 需要的 `Image.legacy-entry`。

## 已知限制

- 没有官方 Mobian 设备支持，也没有上游内核提交。
- 原生 Wi-Fi/蓝牙是否实装未确认。
- 相机只有采集实验。
- 深睡、温控策略和电量校准未完成。
- 性能选项（cpuidle、HS400、1.992 GHz）会改变构建 ID，boot 与 rootfs
  必须成对重建。
- 8 GiB 直写比两级 pmOS 路径更慢、实机验证次数更少；两者使用同一套
  recovery 分块传输代码。

## 安全说明

- rootfs 构建会生成随机密码，首次登录强制修改，root 账户锁定。
- SSH 密码认证默认开启，仅用于首次接入；不要把 22 端口暴露到公网。
- 原厂 U-Boot/trust 保留，没有 verified boot 或内核签名。
- 历史预编译镜像使用过已知测试口令；分发二进制前必须重建 rootfs。
- GPS 可能在设备本地缓存 `/var/lib/gpsd/last_fix.json`；不要打进镜像或日志。

## 文档

| 文档 | 内容 |
|---|---|
| [docs/INSTALL.zh-CN.md](docs/INSTALL.zh-CN.md) | 安装、迁移、回滚 |
| [docs/BUILD-ENV.zh-CN.md](docs/BUILD-ENV.zh-CN.md) | 构建环境与内核重建 |
| [docs/ADAPTATION-TODO.zh-CN.md](docs/ADAPTATION-TODO.zh-CN.md) | 当前状态与待办 |
| [docs/KERNEL-TESTS.zh-CN.md](docs/KERNEL-TESTS.zh-CN.md) | 内核实验与实测数据 |
| [docs/PERFORMANCE.zh-CN.md](docs/PERFORMANCE.zh-CN.md) | 帧率、CPU/GPU/DDR、输入法 |
| [docs/MOBILE-POWER.zh-CN.md](docs/MOBILE-POWER.zh-CN.md) | 电源域与休眠边界 |
| [docs/GPS-MOBIAN.zh-CN.md](docs/GPS-MOBIAN.zh-CN.md) | GPS 接线、gpsd、GeoClue |
| [docs/USB-DATA-RECONNECT.zh-CN.md](docs/USB-DATA-RECONNECT.zh-CN.md) | USB 重连问题 |
| [docs/FILESYSTEMS.zh-CN.md](docs/FILESYSTEMS.zh-CN.md) | exFAT/NTFS3/FUSE |
| [docs/CHARGING-HOTPLUG.zh-CN.md](docs/CHARGING-HOTPLUG.zh-CN.md) | 墙充与 PHY 通知 |
| [docs/IMAGE-AUDIT.zh-CN.md](docs/IMAGE-AUDIT.zh-CN.md) | 交付镜像审计 |
| [docs/刷写与恢复.zh-CN.md](docs/刷写与恢复.zh-CN.md) | 刷写与恢复细节 |
| [packages/gps](packages/gps/README.zh-CN.md) | 独立 GPS 源码包 |
| [packages/storage](packages/storage/FILESYSTEMS.zh-CN.md) | 独立存储配置包 |
| [pmos/README.md](pmos/README.md) | postmarketOS 包、镜像与 GPS |
| [docs/RELEASE.md](docs/RELEASE.md) | 维护者发布流程（上传 Release 的操作） |
| [docs/PACKAGING.md](docs/PACKAGING.md) | 仓库与 Release 附件分别放什么 |
| [docs/PUBLISHING.md](docs/PUBLISHING.md) | 从私有工作区到公开 GitHub 仓库/Release 的清单 |
| [docs/archive](docs/archive/) | 早期 postmarketOS 记录 |

部分文档引用 `analysis/`、`artifacts/`、`live/`；这些是开发证据目录，
不随源码仓库发布。

## 许可证

原创代码、脚本和文档为 MIT（`LICENSE`）。内核补丁、设备树和板级驱动
保留文件内 SPDX，通常为 `GPL-2.0-only`，范围见 `LICENSES/README.md`。
第三方组件和固件见 `THIRD-PARTY.md`。README 截图中的壁纸/图标版权归
各自作者，仅作界面示意，如介意可自行替换 `docs/images/`。

分发内核二进制、`boot.img` 或 rootfs 镜像时，需要同时提供该构建对应的
完整源码、配置和构建说明。

## 致谢

Linux、Mobian、Debian、postmarketOS、Phosh、GNOME、Mesa/Panfrost、
BusyBox，以及 RK3399 主线化社区。早期 postmarketOS 工作保留在
`docs/archive/`。

---

## English summary

An experimental mainline Linux port for the ErenEben M10 (RK3399, 4 GiB,
1536×2048 dual-DSI, Wacom). Mobian 13 Phosh is the primary userspace; an
earlier postmarketOS port is included as a fallback. Display, touch, pen,
Panfrost, speakers, USB-A host, RNDIS/ACM networking, SSH, GPS and 2 A wall
charging work. The built-in wireless hardware is still unidentified; an
optional external AIC8800D80 USB Wi-Fi + Bluetooth dongle is supported by the
shipped driver and firmware. Cameras, suspend and battery calibration are
incomplete. Boot and kernel images are written from the stock recovery in
verified 8 MiB chunks; the stock bootloader, trust and recovery are preserved.
Source is MIT; kernel-derived files are GPL-2.0; the AIC8800 driver and its
two firmware sets are GPL-2.0 (see THIRD-PARTY.md). Other vendor firmware
images are not redistributed. Release images are distributed through the
repository's Releases page.
