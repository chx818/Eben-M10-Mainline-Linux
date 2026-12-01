# 工具

| 工具 | 用途 |
|---|---|
| `flash_wizard.py` | 交互式低门槛刷机/预检/还原原厂 boot 向导（配合 `flash-mobian.bat`/`.sh`） |
| `fetch_official.py` | 下载并校验官方 Mobian Rockchip 镜像 |
| `fetch_linux.py` | 下载/解压并校验 Linux 7.3.6 源码 |
| `build_helpers.py` | 编译 `m10-boot-guard`、`m10-reboot-mode`、`m10-gps-power` |
| `make_legacy_entry.py` | 生成原厂 U-Boot 需要的 `Image.legacy-entry` 跳板 |
| `build_boot.py` | 组装 Android boot 镜像与 initramfs |
| `build_rootfs.py` | 从官方镜像 + overlay 生成 Mobian rootfs |
| `flash_boot.py` | 运行中 Mobian 的 boot 预检/备份/写入/读回（SSH） |
| `install_from_recovery.py` | 从原厂 recovery 直接安装 Mobian（Android → Mobian） |
| `recovery_transfer.py` | recovery ADB 分块传输/逐块读回（install 工具使用） |
| `usb_ssh.py` | USB/LAN SSH + sudo 传输（凭据仅从环境变量读取） |
| `device_access.py` / `device_lan.py` | 连接设备 |
| `observe_gps.py` | 通过 gpsd 观察 NMEA/JSON，不保存坐标 |
| `m10-gnss-assist.py` | 时间/粗略位置辅助帧（独立实现） |
| `test_gnss_assist.py` | 辅助帧参考向量测试 |
| `observe_gnss_signal.py` | 只读观察 GNSS 信号质量 |
| `device_test_filesystems.py` | 设备端 exFAT/NTFS3/FUSE 挂载测试 |
| `apply-daily-storage-config.sh` | 把存储增量应用到已有内核构建 |
| `check_release.py` | 发布前扫描密码/路径/MAC/凭据 |
| `migration/install_pmos_from_android.py` | Android recovery → pmOS（备选链第 1 步） |
| `migration/install_mobian.py` | 运行中的 pmOS → Mobian（备选链第 2 步） |

## 环境变量

设备相关：

```sh
export M10_HOST=172.16.42.1
export M10_USER=m10
export M10_PASSWORD='...'
```

构建相关见根 README。凭据不写入仓库、不打印、不落日志。

## 依赖

Python 3.11+；`paramiko`、`pyserial` 仅设备/GPS 工具需要。构建脚本还需要
`gcc-aarch64-linux-gnu`、`cpio`、`device-tree-compiler`、`qemu-user-static`
（x86_64 构建 arm64 rootfs 时）。
