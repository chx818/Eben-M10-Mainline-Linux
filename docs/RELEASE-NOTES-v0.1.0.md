# M10 Mobian WIP 2026-12-01

E人E本 M10（RK3399，4 GiB，双 DSI 1536×2048，Wacom）的主线 Linux 移植快照，
主用户空间为 **Mobian 13 Phosh**。这是实验性移植，不是 Mobian 官方设备支持。

## 镜像

| 文件 | SHA256 |
|---|---|
| `mobian-m10-boot.img` | `7aed54ee2a60f778c1d04b32d48bf19c2f05ab101fbe6e7ef218ef83ce6b8a56` |
| `mobian-m10-boot.img.gz` | `9c47e665c5a208e28af3f2bc1e32a14a22b12d2a103ebdc8eb2d6f3caa2a7ef4` |
| `mobian-m10-rootfs.img.gz` | `d76d513dc0c6d4bf1244a38afccf483de6827e7ae0bef16e01835dbbba1d0f01` |

`build_id`：`7f18d3b13129a6854f111f5f22ef5aa4f0b03061d2751692045bb45e714d2dd4`
（boot 与 rootfs 必须成对使用）。

rootfs 为 2026-12-01 用当前源码重建：随机初始密码、首次登录强制改密、root 已锁定；
镜像内不含历史测试口令、SSH 主机密钥、GPS 位置缓存或构建日志。

## 主要功能

- 显示：双 DSI 1536×2048 @ 59.72 Hz（246 MHz 时钟），冷启动正常；
- 触摸 / Wacom 4096 级压感；Panfrost GPU；外放/耳机（耳机麦克风未完整验收）；
- USB-A Host（U 盘/键鼠/USB 网卡）；Micro-USB RNDIS/ACM + SSH；
- GPS（UART3 + gpsd/GeoClue，按需供电）；exFAT/NTFS3/FUSE 存储；
- 墙充 DCP 2 A 修复；
- **外接 AIC8800D80 USB Wi-Fi/蓝牙二合一网卡**：内置树外驱动 + legacy-mcu1
  固件，插上即用（Wi-Fi 关联/连接、蓝牙扫描/被发现/配对；开机自动可见）；
- 可选实验项（自行加环境变量构建）：cpuidle/tickless、eMMC HS400 ES、
  A72 1.992 GHz OPP。

## 已知问题

- 内置无线硬件是否实装仍未确认；内置无线驱动不包含；
- 相机仅有采集实验；suspend 未启用（内核不含 `CONFIG_SUSPEND`）；
- 电量计未校准；USB 拔插偶发需要重新枚举；
- 部分早期文档中的实验脚本未随仓库提供。

## 刷机

请先备份原厂 boot/recovery/system/userdata，并按根 `README.md` 的步骤操作
（需要原厂 recovery、adb、Python 3；8 GiB 直写镜像约 1 小时）。
首次启动 900 秒内需要确认首启守护，首次登录需要修改初始密码。

## 许可

仓库原创部分 MIT；内核/驱动衍生文件 GPL-2.0（见 `LICENSES/README.md`、
`THIRD-PARTY.md`）。原厂 Android 镜像、U-Boot/trust/recovery 不在本仓库分发。
