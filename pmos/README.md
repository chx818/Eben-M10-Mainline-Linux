# postmarketOS 早期移植（备选）

这是 M10 的 **postmarketOS / Phosh 早期移植**，对应内核 `7.3.6-m10` #24、
设备包 r9（2026-11-26 交付）。它比 Mobian 版早，功能也更少；保留它是因为
板级内核适配是共用的，且作为 Mobian 出问题时的回退链。

> 当前主推的是 Mobian 版（根 README 的方式 A/B）。pmOS 的 rootfs 在
> 3 GiB 的 `system` 分区，Mobian 在 58 GiB 的 `userdata`；两者可以按
> “先 pmOS 再 Mobian”或反向迁移。

## 状态

| 功能 | 状态 |
|---|---|
| 显示（双 DSI 1536×2048）、触摸、Wacom、Panfrost | 可用 |
| 扬声器/耳机（RT5651）、USB-A Host、RNDIS/ACM、SSH | 基本可用 |
| 硬件看门狗 / 首启回退原厂 recovery | 可用 |
| GPS UART3 | 内核/DT 已启用；**rootfs 未预装 gpsd**，需手动配置 |
| 相机 | 仅独立实验，正式镜像不含 |
| 内置 Wi-Fi/蓝牙 | 硬件实装未知 |
| 电量计、深睡、充电完整周期 | 未完成/未验证 |
| 性能优化 | 早期 #24 内核；Mobian 后期的 cpuidle/HS400/1992 MHz 等未全部回移 |

## 镜像

历史交付文件名：

| 文件 | 字节数 | 写入 |
|---|---:|---|
| `android-postmarketos-device.img` | 22,880,256 | boot (p6) |
| `pmos-eben-m10-rootfs.img` | 3,054,501,888 | system (p10) |

SHA-256：

```text
fde7038955aef2867679e101bdd82203a7135ed86c61496085cd511b5e66ac9e  android-postmarketos-device.img
c3a5cd6febc1efc1b391e4d41358bdf66e884e10936d410eada15d1da9863b1c  pmos-eben-m10-rootfs.img
```

这些镜像不随源码仓库发布，使用发布资产或本地备份。早期镜像的账户策略
与当前构建不同；重新构建的 rootfs 会生成随机密码并强制首次登录修改。

## 从 Android 安装

原厂 recovery 主菜单（音量上 + USB），然后：

```sh
python3 tools/migration/install_pmos_from_android.py \
  --boot android-postmarketos-device.img \
  --system pmos-eben-m10-rootfs.img \
  --system-backup stock-system.img \
  --write --accept-data-loss
```

- 只写 system、boot；userdata、recovery、U-Boot/trust 不动。
- 需要完整 3 GiB 原厂 `system.img` 作为回滚；脚本会备份当前 boot 到
  `dist/stock-backup/boot-before-pmos.img`。
- 启动后通过 USB RNDIS（`172.16.42.1`）或串口 `ttyGS0` 登录。

## GPS（需要手动装）

pmOS 镜像没有预装 gpsd。内核 DT 已启用 UART3（`/dev/ttyS3`，9600 8N1），
GPIO4_D5 是 GPS 电源使能：

```sh
sudo apk add gpsd gpsd-clients
sudo gpsd -b -n -s 9600 /dev/ttyS3
cgps -s
```

pmOS 的 OpenRC 没有 Mobian 那套 `m10-gps-power` 按需供电/GeoClue 桥接；
长期使用需要自己写 initd 控制 GPIO4_D5，或保持供电。定位本身依赖天线环境；
Mobian 版已完成 3D 定位/按需供电验收，pmOS 版没有为此重新验收。

## 从源码构建

```sh
# 1. 准备 pmaports
git clone https://gitlab.postmarketos.org/postmarketOS/pmaports.git
cd pmaports

# 2. 放入设备包和内核包
cp -r /path/to/release/pmos/device-eben-m10 device/testing/
cp -r /path/to/release/pmos/linux-eben-m10 device/testing/

# 3. 用 pmbootstrap 构建
pmbootstrap init          # device: eben-m10
pmbootstrap build linux-eben-m10
pmbootstrap build device-eben-m10
pmbootstrap install
```

`linux-eben-m10/APKBUILD` 的 `sha512sums` 已按本地文件填好；内核 tarball
由 abuild 下载并校验。注意该配方是 **r9 时期**的内核，不含 Mobian 后期
全部补丁/配置；要获得最新内核，请按根 README 的 `kernel/` + `scripts/`
重建，并把新配置/补丁更新到该 APKBUILD。

## 从 pmOS 迁移到 Mobian

```sh
export M10_HOST=172.16.42.1 M10_USER=m10 M10_PASSWORD='...'
export M10_DIST="$PWD/dist" M10_BACKUP_DIR="$HOME/m10-build/pmos-backup"
python3 tools/migration/install_mobian.py root
python3 tools/migration/install_mobian.py boot
```

若没有 pmOS 回滚备份，给两条都加 `--allow-reflash-rollback`；回滚方式是
重新执行上面的 Android → pmOS 安装。

## 许可

设备包 `device-eben-m10` 为 MIT；内核包/补丁/设备树沿用 Linux 的
GPL-2.0。第三方组件见根 `THIRD-PARTY.md`。
