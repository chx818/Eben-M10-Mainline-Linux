# M10 Mobian WIP 2026-12-01

E人E本 M10（RK3399，4 GiB，双 DSI 1536×2048，Wacom）的主线 Linux 7.3.6 移植快照，主用户空间为 **Mobian 13 Phosh**。这是实验性移植，不是 Mobian 官方设备支持。

## 镜像与校验

| 文件 | SHA-256 |
|---|---|
| `mobian-m10-boot.img` | `f73d57255011e450d2008b4f64cd2ed783dac15fe22a089918fc403ac39011bc` |
| `mobian-m10-boot.img.gz` | `f74ff1819b2827650b893c78c268692be25abd8444c0afe2642ec9d529fb671e` |
| `mobian-m10-rootfs.img.gz` | `21124ea69fe376a2a6333f580a6449fae929c4210c08e109e73a9ae2a705b030` |

`build_id`：`eddda9b67e55da2aceb6a7fd342746b40d226727f6ae77decf7cffecdfd44c54`（`boot` 与 `rootfs` 必须成对使用）。

- 账户与密码：默认用户 `m10`，公开预编译密码 `mobian`（`root` 已锁定）；进入系统后请尽快执行 `passwd` 修改。
- 镜像内已清除 SSH 主机密钥、`machine-id`、GPS 位置缓存与构建日志。

## 主要功能

- **显示与触控**：双 DSI `1536×2048` @ 59.72 Hz（246 MHz），FT5822 触摸，Wacom 4096 级压感与自动旋转，Panfrost GPU；
- **音频与硬解**：RT5651 + 树内 `snd-soc-simple-amplifier` 外放/耳机；`rkvdec` 无状态硬解（GStreamer）；
- **存储与性能**：eMMC **HS400 Enhanced Strobe**、A72 **1.992 GHz** OPP、PSCI `cpuidle`（`menu`）+ `NO_HZ_IDLE`、exFAT/NTFS3/FUSE；
- **连接与定位**：USB-A Host、Micro-USB RNDIS/ACM + SSH、墙充 DCP 2 A 修复、UART3 GPS（`gpsd`/GeoClue 按需供电）；
- **外接 AIC8800D80 USB Wi-Fi/蓝牙二合一网卡**：内置树外驱动 + `legacy-mcu1` 固件 + `btusb`，插上即用。

## 已知限制

- 平板内置无线硬件尚未确认是否实装；相机仅有采集实验；`CONFIG_SUSPEND` 未启用（息屏为空闲而非深睡）；电量计未校准；USB 拔插偶发需要重枚举；默认屏幕键盘仅英文（中文输入法未预置）。

## 低门槛刷机

1. 先备份平板内的个人资料；
2. 下载本 Release 附件与仓库源码放到同一目录，运行 `sha256sum -c --ignore-missing SHA256SUMS` 校验；
3. Windows 双击 `flash-mobian.bat`（Linux/macOS 运行 `sh flash-mobian.sh`），按提示关机按住音量上插 USB 进入原厂 Recovery 即可自动备份原厂 `boot` 并写入（约 10–15 分钟）；
4. 开机自动扩满 54.8 GiB `userdata`，桌面/SSH 就绪后自动确认首启守护并停用硬件看门狗。

## 许可

仓库原创部分 MIT；内核/驱动衍生文件、BusyBox 及 AIC8800 驱动/固件均为 GPL-2.0（见 `LICENSES/README.md` 与 `THIRD-PARTY.md`）。原厂 Android 镜像、U-Boot/trust/recovery 不在本仓库分发。
