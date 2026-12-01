# 安装与回滚

本文对应**当前源码树**的构建产物。历史阶段的 pmOS 安装记录见
`archive/`；如果你只想把现成镜像刷进去，先读根 `README.md` 的“刷入”。

## 产物与配对

| 文件 | 用途 |
|---|---|
| `dist/mobian-m10-boot.img` | 内核 + DTB + initramfs，写入 boot（p6） |
| `dist/mobian-m10-rootfs.img.gz` | Mobian 根文件系统，写入 userdata（p15） |
| `dist/boot-manifest.json` | 内核/DTB/ramdisk 哈希、分区、首启参数 |
| `dist/rootfs-manifest.json` | 官方镜像来源、overlay、内核/模块哈希 |
| `dist/SHA256SUMS.*` | 校验 |

boot 和 rootfs 必须来自同一次构建。换内核时 `/lib/modules/7.3.6-m10`
必须同步替换；只换 `Image` 会留下旧 split-BTF 模块。

## 物理布局

512 字节扇区：

| 分区 | 起始 LBA | 扇区数 | 说明 |
|---|---:|---:|---|
| boot | 122880 | 65536 | 内核/initramfs |
| userdata | 7144512 | 114998208 | Mobian 根（约 54.8 GiB） |
| recovery | 188416 | 131072 | 保留原厂 |
| system | 811008 | 6291456 | 原 pmOS 根，迁移时保留 |

在设备上复核：

```sh
cat /sys/class/block/mmcblk0p6/start    # 122880
cat /sys/class/block/mmcblk0p15/start   # 7144512
```

不要写 U-Boot/trust/misc/resource，也不要写通用 Rockchip 整盘镜像。

## 方式 A：从原厂 recovery 直接安装（Android → Mobian）

复用 Android → postmarketOS 已验证的 recovery 分块传输：8 MiB 一块推入
recovery RAM，校验后 `dd`（全零块本地写零），再在设备端做逐块 SHA-256 读回校验。

推荐使用一键向导（自动找 `adb`、自动备选下载 `platform-tools`、自动校验并引导操作）：

- Windows：双击根目录 `flash-mobian.bat`
- Linux / macOS：`sh flash-mobian.sh`

命令行方式：

```sh
# 关机，按住音量上插 USB，进入原厂 recovery 主菜单
python3 tools/install_from_recovery.py \
  --boot dist/mobian-m10-boot.img \
  --rootfs dist/mobian-m10-rootfs.img.gz

python3 tools/install_from_recovery.py \
  --boot dist/mobian-m10-boot.img \
  --rootfs dist/mobian-m10-rootfs.img.gz \
  --write --accept-data-loss
```

- 先写 userdata，最后写 boot；rootfs 失败时 Android boot 未动。
- 当前 boot 先备份到 `dist/stock-backup/boot-before.img`。
- `--restore-boot --write` 可把该备份写回。
- 跳过全零块与端上哈希校验后，实际仅传有效数据（~10–15 分钟量级）。
- 只写 userdata/boot，不写 recovery、U-Boot、trust、misc、system。

## 方式 B：从 postmarketOS 迁移（已验证）

前提：平板仍运行本项目的 postmarketOS，USB RNDIS 正常，电脑有完整
pmOS boot/system 回滚备份。

```sh
export M10_HOST=172.16.42.1 M10_USER=m10 M10_PASSWORD='...'
export M10_DIST="$PWD/dist"
export M10_BACKUP_DIR="$HOME/m10-build/pmos-backup"

python3 tools/migration/install_mobian.py root
python3 tools/migration/install_mobian.py boot
```

- `root`：清空 userdata，流式写入 rootfs，整段读回校验并扩容；仍从 pmOS 启动。
- `boot`：确认新根 build-id 后写 boot，读回校验并重启。
- 脚本校验 p6/p15 的起始和长度，不适用于其他 RK3399 平板。

`apply update from adb` 只接受 OTA 包，不能 sideload raw rootfs；直接安装
用方式 A。

## 方式 C：先 pmOS 再 Mobian（备选/回退链）

如果方式 A 的 8 GiB userdata 写入不稳，走两级已验证路径：

```sh
# 1) 原厂 recovery：Android -> pmOS（只写 system/boot）
python3 tools/migration/install_pmos_from_android.py \
  --boot pmos-boot.img \
  --system pmos-rootfs.img \
  --system-backup stock-system.img \
  --write --accept-data-loss

# 2) 启动 pmOS 后：pmOS -> Mobian
export M10_HOST=172.16.42.1 M10_USER=m10 M10_PASSWORD='...'
export M10_DIST="$PWD/dist" M10_BACKUP_DIR="$HOME/m10-build/pmos-backup"
python3 tools/migration/install_mobian.py root
python3 tools/migration/install_mobian.py boot
```

- 需要完整 3 GiB 原厂 `system.img` 备份和 pmOS 的 boot/system 镜像；
  这些厂商/pmOS 二进制不随源码仓库发布。
- 第 1 步把 pmOS 写到 system（p10），userdata 不动；第 2 步再把
  userdata（p15）换成 Mobian 并写 boot。
- 第 1 步的当前 boot 备份在 `dist/stock-backup/boot-before-pmos.img`。

## 更新内核：运行中的 Mobian（已验证）

```sh
python3 tools/flash_boot.py --image dist/mobian-m10-boot.img
python3 tools/flash_boot.py --image dist/mobian-m10-boot.img --write --reboot
```

默认只预检；`--write` 才会：

1. 检查板型与 p6 起始 LBA；
2. 备份当前 boot 到 `/var/lib/m10-backups/flash-boot/`；
3. 上传并校验 SHA256；
4. `dd` 到 p6，读回比较；
5. 可选重启。

失败时保留设备上的原 boot 备份，可用同一工具写回。

## 更新 rootfs

不能在运行中的 Mobian 里覆盖根分区。重装回到原厂 recovery 用方式 A，
或从 postmarketOS 用方式 B。

## 首次启动与确认

1. 接 USB（或网线），等待 Phosh。
2. USB 网络：平板 `172.16.42.1`，电脑 `172.16.42.2`；SSH 用户 `m10`。
3. 首启有 900 秒保护窗口：
   - 公开预编译 Release 镜像带有 `/etc/eben-m10-auto-confirm`，在 Phosh/Phoc/DRM/SSH 全部就绪后会自动完成 `m10-boot-guard confirm` 并停用看门狗；
   - 自行构建（未开 `M10_AUTO_CONFIRM_BOOT=1`）或用 `flash_boot.py` 热更新实验内核时，需在 900 秒内手动确认：
     ```sh
     sudo /usr/sbin/m10-boot-guard confirm "$(cat /etc/eben-m10-build-id)"
     ```
     成功输出 `OK confirmed; watchdog inactive; normal fallback`。
4. 公开镜像默认密码为 `mobian`，登录后请用 `passwd` 修改；私有构建首次登录会强制改密。
5. 首次启动会自动把根文件系统扩到整个 userdata
   （`m10-growfs.service`）。失败时可手动执行：

   ```sh
   sudo resize2fs /dev/mmcblk0p15
   ```

若超时/失败，守护会设置易失 recovery 标记并回到原厂 recovery。彻底关机
再开机可清除该标记；仍失败则检查 boot 镜像、分区和串口日志。

## 回滚

- 新内核能启动：用 `flash_boot.py` 写回备份，或从
  `/var/lib/m10-backups/` 恢复。
- 不能启动：原厂 recovery 中 `adb root`，按 **by-name** 解析分区后写回
  完整 boot/system 备份。recovery 的分区编号与 Android/主线不同，不要
  照抄 `mmcblk0p6`。
- Rockchip download（关机同时按音量上下插 USB）是更底层兜底，只写自己的
  备份，不写整包固件。

## USB 网络与串口

- 平板 `172.16.42.1/24`，电脑 `172.16.42.2`。
- 用户 `m10`；密码由构建脚本生成或由你通过 `M10_PASSWORD` 指定。
- 串口 gadget 为 `ttyGS0`，Windows 通常显示 COM3。
- USB RNDIS 不等于 Windows 互联网共享；需要外网时用 USB-A 网卡或 Wi-Fi。

## 安全

- rootfs 构建生成随机密码并强制首次修改；默认开启 SSH 密码认证。
- 不要把 22 端口暴露到公网；优先 USB RNDIS 或受信 LAN。
- 发布二进制前删除 `/var/lib/gpsd/last_fix.json`、日志和任何测试凭据。

## 构建环境

当前仓库的构建入口：

```sh
./scripts/build-kernel.sh
./scripts/build-boot.sh
M10_PASSWORD='...' ./scripts/build-rootfs.sh
```

历史构建环境记录见 [BUILD-ENV.zh-CN.md](BUILD-ENV.zh-CN.md)（包含旧工作区
路径，部分步骤已被上面的脚本取代）。
