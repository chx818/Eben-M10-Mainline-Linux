# 迁移工具

这里是从 Android / postmarketOS 迁移到 Mobian 的**备选链**：

```text
Android recovery --(install_pmos_from_android.py)--> pmOS
pmOS --(install_mobian.py root/boot)--> Mobian
```

主路径是根 README 的“方式 A”：原厂 recovery 直接写 Mobian 的
userdata + boot。下面这条链用于方式 A 的 8 GiB 传输不稳时回退，或者
设备本来就已经是 pmOS 的情况。

## 第 1 步：Android recovery → pmOS

需要：

- 原厂 recovery + root ADB（音量上插 USB）；
- pmOS 的 boot 镜像（约 22 MiB）和 system 镜像（约 3 GiB）；
- **完整 3 GiB 原厂 `system.img` 备份**（用于回滚）；
- `initramfs/busybox`。

pmOS 的设备包/内核包和镜像说明见 [../../pmos/README.md](../../pmos/README.md)。

```sh
python3 tools/migration/install_pmos_from_android.py \
  --boot pmos-boot.img \
  --system pmos-rootfs.img \
  --system-backup stock-system.img \
  --write --accept-data-loss
```

只写 `system` 和 `boot`，不写 userdata、recovery、U-Boot/trust。
当前 boot 会备份到 `dist/stock-backup/boot-before-pmos.img`。

## 第 2 步：pmOS → Mobian

启动 pmOS，确认 USB RNDIS/SSH 后：

```sh
export M10_HOST=172.16.42.1 M10_USER=m10 M10_PASSWORD='...'
export M10_DIST="$PWD/dist"
export M10_BACKUP_DIR="$HOME/m10-build/pmos-backup"

python3 tools/migration/install_mobian.py root
python3 tools/migration/install_mobian.py boot
```

`M10_BACKUP_DIR/manifest.json` 必须列出 `boot-full.img` 与
`system-full.img.gz` 及其 SHA256；脚本会校验。`root` 阶段把 Mobian
rootfs 写入 userdata，`boot` 阶段核对新根 build-id 后才写 boot。

## 回滚

- 第 1 步失败：原厂 recovery 仍在；用 `boot-before-pmos.img` 写回 boot，
  需要时用 `stock-system.img` 写回 system。
- 第 2 步失败：首启守护会回到 recovery；用 pmOS 备份或 `--restore-boot`
  回退。
- 这些厂商/pmOS 镜像不随源码仓库发布，请使用你保留的发布资产。
