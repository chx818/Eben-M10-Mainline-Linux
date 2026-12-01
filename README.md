# ErenEben M10 Linux

E人E本 M10（Rockchip RK3399 / 4 GiB / 双 DSI 1536×2048 / Wacom 电磁笔）的 **Linux 7.3.6 主线内核移植**。
主桌面系统为 **Mobian 13 Phosh**，另附早期 **postmarketOS** 设备包作为备选源码。

> **安全边界**：本项目保留原厂 U-Boot、trust 与 recovery 不动；只刷写 `boot` 与 `userdata` 分区，刷机前自动备份原厂 `boot`，可随时退回原厂 Android。实验性移植，不建议作为唯一主力工作机。

![Mobian 13 Phosh running on the ErenEben M10](docs/images/m10-screen.png)

---

## 硬件适配状态

| 模块 | 状态 | 说明 |
|---|---|---|
| 屏幕显示 | ✅ 可用 | 双 DSI `1536×2048` @ 59.72 Hz（246 MHz），冷启动正常 |
| 触摸与 Wacom 笔 | ✅ 可用 | FT5822 十指触控 + Wacom 4096 级压感与屏幕自动旋转 |
| GPU 加速 | ✅ 可用 | Panfrost 开源驱动（Mesa） |
| 视频硬件解码 | ✅ 可用 | `rkvdec` 无状态解码（GStreamer H.264 / H.265 / VP9） |
| 音频外放 / 耳机 | 🟡 部分 | RT5651 + 树内功放可用（偶发轻“啪”声）；耳机线控与麦克风待完整验收 |
| eMMC 与存储格式 | ✅ 可用 | eMMC **HS400 Enhanced Strobe**，支持 exFAT / NTFS3 / FUSE / UAS |
| CPU 与待机省电 | ✅ 可用 | A53 1.42 GHz / A72 1.992 GHz OPP，PSCI `cpuidle`（`menu`）+ `NO_HZ_IDLE` |
| GPS 定位 | ✅ 可用 | UART3 + `gpsd` / GeoClue 按需上电、用完断电，室外 3D 定位约 1 m |
| USB-A Host | ✅ 可用 | 支持 U 盘、键鼠、有线/无线 USB 网卡 |
| USB 调试网络 | 🟡 部分 | Micro-USB RNDIS 网卡 + ACM 串口 + SSH；拔插后偶发自动重枚举 |
| 墙充快充 | 🟡 部分 | DCP 2 A 墙充已修复；电脑 SDP/CDP、充满截止与温控策略未完成 |
| 外接 USB 无线/蓝牙 | ✅ 可用 | 已内置 **AIC8800D80** 二合一网卡驱动与固件，即插即用 |
| 内置 Wi-Fi / 蓝牙 | ❓ 未知 | 原厂硬件是否实装尚未确认 |
| 相机 / 深睡 / 电量计 | ❌ 未完成 | 相机仅采集实验；`CONFIG_SUSPEND` 未启用（息屏为空闲而非深睡）；电量计未校准 |

---

## 快速刷入（低门槛一键向导）

### 1. 准备条件

- 电脑安装 **Python 3**（Windows 安装时请勾选 *Add Python to PATH*）。
- 一根支持数据传输的 Micro-USB 数据线，平板电量建议 ≥ 50%。
- 下载本项目源码包（或执行 `git clone https://github.com/chx818/Eben-M10-Mainline-Linux.git`），并从 **[Releases 页面](https://github.com/chx818/Eben-M10-Mainline-Linux/releases)** 下载以下附件放到同一个目录（或放进仓库的 `dist/` 目录）：
  - `mobian-m10-boot.img`
  - `mobian-m10-rootfs.img.gz`
  - `boot-manifest.json`、`rootfs-manifest.json`
  - `SHA256SUMS`

校验下载文件（Linux / macOS / Git Bash）：

```sh
sha256sum -c --ignore-missing SHA256SUMS
```

> **刷前提醒**：安装 Mobian 会清空 Android 的 `userdata` 分区（相当于恢复出厂设置），请先自行备份平板内的个人资料。刷机向导会自动备份原厂 32 MiB `boot` 分区。

### 2. 运行一键刷机向导

- **Windows**：双击根目录下的 **`flash-mobian.bat`**
- **Linux / macOS**：终端执行 `sh flash-mobian.sh`

向导会自动完成以下流程（耗时约 **10–15 分钟**）：
1. 自动查找本机 `adb`（如未安装，可一键自动下载 Google 官方 `platform-tools`）；
2. 自动识别下载好的 `mobian-m10-boot.img` 与 `mobian-m10-rootfs.img.gz` 并核对 SHA-256；
3. 引导你进入原厂 Recovery（**关机 → 按住音量上键不放插 USB**）；
4. 校验板型与分区布局，自动备份原厂 `boot` 到 `dist/stock-backup/boot-before.img`；
5. 经你输入 `YES` 确认后，**先写 `userdata`（跳过空零块本地清零 + 逐块端上 SHA-256 校验），最后写 `boot`**；如果 `rootfs` 写入失败，原厂 `boot` 不会动；
6. 写入校验通过后自动重启进入 Mobian 13 Phosh。

<details>
<summary>命令行手动刷机（给习惯 CLI 的用户）</summary>

```sh
# 1. 平板进入原厂 Recovery（关机按住音量上插 USB）后先运行只读预检：
python3 tools/install_from_recovery.py \
  --boot dist/mobian-m10-boot.img \
  --rootfs dist/mobian-m10-rootfs.img.gz

# 2. 预检通过后正式写入：
python3 tools/install_from_recovery.py \
  --boot dist/mobian-m10-boot.img \
  --rootfs dist/mobian-m10-rootfs.img.gz \
  --write --accept-data-loss
```

</details>

### 3. 首次启动与登录

- **自动扩容与首启保护**：首次开机后系统会自动把 6 GiB 根文件系统扩满整个 54.8 GiB `userdata` 分区（`m10-growfs.service`）。当桌面（Phosh/Phoc）、DRM 与 SSH 全部就绪后，系统会自动确认首启守护并停用硬件看门狗；如果早期启动失败，900 秒看门狗会自动把设备安全退回原厂 Recovery。
- **默认登录信息**（官方预编译 Release 镜像）：
  - 用户名：`m10`
  - 默认密码：`mobian`
  - 请在进入桌面或 SSH 后**立即执行 `passwd` 修改默认密码**（`root` 账户默认锁定，使用 `sudo` 提权）。
- **USB 有线网络 / SSH**：
  - 平板地址 `172.16.42.1`，电脑端 `172.16.42.2`：`ssh m10@172.16.42.1`
  - 串口调试设备为 `ttyGS0`（Windows 下通常显示为 `COM` 口）。
  - *Windows 提示*：如果插入运行中的 Mobian 后电脑没有识别出 USB 网卡，请在设备管理器中将该未知 RNDIS 设备手动指定驱动为 **Remote NDIS Compatible Device**（或直接插外接 USB Wi-Fi 网卡连接局域网）。

---

## 救砖与退回原厂 Android

- **通过一键向导退回**：关机按住音量上插 USB 进入原厂 Recovery，运行 `flash-mobian.bat` / `flash-mobian.sh` 选择 **`[3] 从本地备份恢复原厂 Android boot`**。
- **命令行退回**：
  ```sh
  python3 tools/install_from_recovery.py --restore-boot --write
  ```
- **彻底变砖兜底**：原厂 Recovery 始终保留；此外关机同时按住**音量上 + 音量下**插 USB 可进入 Rockchip Download 模式，请只刷回你自己备份的原厂分区，切勿刷入来路不明的整盘镜像。

---

## 开发者指南：更新内核与从源码构建

### 通过 SSH 热更新内核（仅更换 `boot`）

如果平板已经运行 Mobian（且系统版本与内核版本匹配），可通过 USB RNDIS 或局域网 SSH 直接更新 `boot`（自动备份当前 `boot` 到 `/var/lib/m10-backups/flash-boot/`）：

```sh
export M10_HOST=172.16.42.1 M10_USER=m10 M10_PASSWORD='<你的密码>'
python3 tools/flash_boot.py --image dist/mobian-m10-boot.img
python3 tools/flash_boot.py --image dist/mobian-m10-boot.img --write --reboot
```

> 更换内核时若修改了模块或内核版本，必须同步更新 rootfs 内的 `/lib/modules/7.3.6-m10`；热刷实验 `boot` 时不会触发首启自动确认，需在 900 秒内运行 `sudo /usr/sbin/m10-boot-guard confirm "$(cat /etc/eben-m10-build-id)"`。

### 从源码完整构建

推荐环境：Debian 13（x86_64 / arm64）或支持 loop 设备的 WSL2：

```sh
sudo apt install build-essential gcc-aarch64-linux-gnu bison flex \
  libssl-dev libelf-dev bc dwarves device-tree-compiler cpio gzip \
  xz-utils python3 python3-paramiko python3-serial e2fsprogs \
  qemu-user-static binfmt-support u-boot-tools
```

如需代理访问外网（GitHub / Debian / Mobian 镜像）：

```sh
export http_proxy=http://127.0.0.1:7890 https_proxy=$http_proxy
export M10_APT_PROXY=$http_proxy
```

按顺序构建（遇到权限位提示时可用 `sh scripts/...` 运行）：

```sh
python3 tools/fetch_official.py   # 下载并校验官方 Mobian Rockchip 基础镜像
sh scripts/build-kernel.sh        # 下载/校验 Linux 7.3.6，打入板级补丁与优化
sh scripts/build-boot.sh          # 编译静态守护 helper，打包 Android boot
# 私有构建（生成随机密码并写入 $M10_BUILD_DIR/initial-password.txt）：
sh scripts/build-rootfs.sh
# 或构建带默认密码与自动首启确认的用户发行版：
M10_PASSWORD='mobian' M10_FORCE_PASSWORD_CHANGE=0 M10_AUTO_CONFIRM_BOOT=1 \
  sh scripts/build-rootfs.sh
```

`build-rootfs.sh` 会自动编译并安装外接 AIC8800 USB 无线/蓝牙驱动与固件（可通过 `M10_ENABLE_AIC8800=0` 关闭）。

<details>
<summary>常用构建环境变量与备选 postmarketOS 说明</summary>

| 变量 | 默认值 | 说明 |
|---|---|---|
| `M10_BUILD_DIR` | `~/m10-build` | 构建工作目录 |
| `M10_KERNEL_SRC` | `$M10_BUILD_DIR/linux-7.3.6` | 内核源码树 |
| `M10_KERNEL_OUT` | `$M10_BUILD_DIR/kernel-out` | 内核输出目录 |
| `M10_DIST` | `./dist` | 构建产物与清单输出 |
| `M10_DOWNLOADS` | `$M10_BUILD_DIR/downloads` | 上游下载缓存 |
| `M10_ENABLE_HS400` | `1` | eMMC HS400 Enhanced Strobe（设 `0` 退回 HS200） |
| `M10_ENABLE_A72_1992` | `1` | A72 1.992 GHz OPP（设 `0` 退回 1.8 GHz） |
| `M10_ENABLE_AIC8800` | `1` | 编译安装外接 AIC8800D80 驱动与固件 |
| `M10_AUTO_CONFIRM_BOOT` | `0` | 设为 `1` 允许完整用户镜像首启自动确认守护 |
| `M10_FORCE_PASSWORD_CHANGE` | `1` | 设为 `0` 关闭首次登录强制改密 |
| `M10_LINUX_TARBALL` | 未设置 | 指定本地离线 `linux-7.3.6.tar.xz` |

早期 **postmarketOS / Phosh** 设备包与内核配方保留在 `pmos/`（安装与构建方法见 [pmos/README.md](pmos/README.md)），适合熟悉 `pmbootstrap` 的开发者做备选或调试参考。

</details>

---

## 文档索引

- **刷机与使用**：[安装与回滚细节](docs/INSTALL.zh-CN.md) · [刷写与分区参考](docs/刷写与恢复.zh-CN.md) · [AIC8800 USB 无线/蓝牙网卡](docs/AIC8800.zh-CN.md) · [GPS 与 GeoClue](docs/GPS-MOBIAN.zh-CN.md)
- **内核与硬件研究**：[编译环境与补丁链](docs/BUILD-ENV.zh-CN.md) · [适配待办与现状](docs/ADAPTATION-TODO.zh-CN.md) · [内核实验矩阵](docs/KERNEL-TESTS.zh-CN.md) · [性能优化分析](docs/PERFORMANCE.zh-CN.md) · [电源与休眠边界](docs/MOBILE-POWER.zh-CN.md) · [USB 重连排查](docs/USB-DATA-RECONNECT.zh-CN.md) · [文件索引全表](docs/README.md)
- **独立源码包与维护**：[独立 GPS 包](packages/gps/README.zh-CN.md) · [独立存储包](packages/storage/FILESYSTEMS.zh-CN.md) · [仓库与附件划分](docs/PACKAGING.md) · [维护者发布流程](docs/RELEASE.md)

---

## 许可证与声明

- 本项目原创脚本、工具、overlay 配置与文档采用 **MIT**（见 [LICENSE](LICENSE)）。
- 内核补丁、设备树、板级驱动及 `drivers/aic8800/`、BusyBox 保留各自 **GPL-2.0** 许可与 SPDX 标识，详见 [LICENSES/README.md](LICENSES/README.md) 与 [THIRD-PARTY.md](THIRD-PARTY.md)。
- 仓库与 Release **不分发** 原厂 Android 固件与专有厂商镜像；README 截图中的壁纸与图标版权归各自作者，仅作界面演示用途。

---

## English Summary

An experimental mainline Linux 7.3.6 port for the **ErenEben M10** tablet (RK3399, 4 GiB RAM, 1536×2048 dual-DSI, Wacom EMR). **Mobian 13 Phosh** is the primary distribution (installed to `userdata`), with an earlier **postmarketOS** port retained under `pmos/`.

- **Working**: Dual-DSI display @ 60 Hz, FT5822 touch, Wacom pen, Panfrost GPU, `rkvdec` stateless hardware video decode, RT5651 speaker/headphone audio, eMMC HS400 ES, PSCI `cpuidle`, UART3 GPS (`gpsd`/GeoClue), USB-A Host, Micro-USB RNDIS/ACM + SSH, 2 A wall charging, and optional external AIC8800D80 USB Wi-Fi/BT dongles.
- **Incomplete / Unknown**: Built-in wireless hardware (unidentified), cameras (capture experiments only), system suspend (`CONFIG_SUSPEND` disabled), and battery fuel-gauge calibration.
- **Low-barrier flashing**: Run `flash-mobian.bat` (Windows) or `sh flash-mobian.sh` (Linux/macOS) from stock recovery (`Vol+` + USB). Stock U-Boot, trust, and recovery are untouched and can be restored anytime.
- **Licenses**: Original tooling/docs are MIT; kernel-derived files, BusyBox, and the AIC8800 driver/firmware are GPL-2.0 (see `THIRD-PARTY.md`).
