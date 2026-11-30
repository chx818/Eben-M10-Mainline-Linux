# 交付镜像离线核对

2026-11-29。用 `debugfs` 直接打开 `artifacts/mobian-m10-rootfs.img.gz` 的解压副本做只读核对
（没有挂载、没有启动平板）。本文件记录**镜像里实际有什么**，与文档承诺逐项对照。

## 1. 身份与内容一致性

| 项目 | 镜像内 | 期望 | 结论 |
|---|---|---|---|
| `/etc/eben-m10-build-id` | `40764fe3…edeeb20f3` | `install-manifest.json` 的 `build_id` | 一致 |
| `/boot/vmlinuz-m10` | SHA256 `2468ea2d…82228e464e` | `artifacts/boot-daily-storage-v3/Image` | **逐字节一致** |
| `/boot/rk3399-m10.dtb` | SHA256 `e07527b4…b1e61f597fb` | 同名 DTB | **逐字节一致** |
| `/boot/config-7.3.6-m10` | 150,953 B | 交付 config | 大小一致 |
| `/lib/modules/7.3.6-m10` | 存在 | 配套模块 | 存在 |
| `gpsd.socket`、`gpsd-geoclue-bridge.socket` | 已启用 | 按需上电设计 | 一致 |
| `gpsd.service` | 未启用 | 设计如此 | 一致 |
| `/etc/default/gpsd` | `DEVICES="/dev/ttyS3"`、`-b -n -s 9600` | GPS 设计 | 一致 |
| `/var/lib/gpsd/last_fix.json` | **不存在** | 公开包不含位置缓存 | 一致 |
| `/etc/systemd/system.conf.d/30-m10-watchdog.conf` | 三个 `WatchdogSec=0` | 停狗 | 一致 |
| `/etc/fstab` | `LABEL=mobian_m10 / ext4 defaults 0 1` | userdata 根 | 一致 |

顺带确认 `/boot/vmlinuz-m10` 是**未加 legacy-entry 外壳的 Image**（22,724,616 B），
不是 `Image.legacy-entry`（22,728,720 B）——两者在 boot 分区里用途不同，别写反。

## 2. 发现的问题

### 2.1 Mobian 自带 gadget 与本项目 gadget 抢同一个 `g1`（高）

见 [USB-DATA-RECONNECT.zh-CN.md](USB-DATA-RECONNECT.zh-CN.md) 第 3.1 节：
`mobile-usb-gadget.service`（`1d6b:0104` + ECM）与 `m10-usb-gadget.service`
（`0525:a4a2` + RNDIS/ACM）都建 `/sys/kernel/config/usb_gadget/g1`，都 `WantedBy=multi-user.target`
且互不相序。已在 overlay 里用 `ConditionPathExists=!/etc/eben-m10-rootfs` 跳过 Mobian 的单位，
并给 M10 的脚本加了“发现外部 gadget 就退出”的保护。**待上机验证。**

### 2.2 启动等待：两套 wait-online 同时启用（中）

`multi-user.target.wants` 同时启用了 `systemd-networkd.service` 与 `NetworkManager.service`，
`network-online.target.wants` 同时启用了 `NetworkManager-wait-online.service` 与
`systemd-networkd-wait-online.service`。网络分工本身是清楚的（`20-m10-usb.conf` 把 `usb0`
标为 NM unmanaged，networkd 只管网线/`usb0`；Wi-Fi 走 NM），但 networkd 的单位默认要等
“所有受管链路可路由”，`usb0` 平时没插线 → 最多空等 120 秒。
已加 `overlay/.../systemd-networkd-wait-online.service.d/30-m10.conf`：`--any --timeout=30`。
NM 那侧保持默认（60 秒），如需缩短可加 `Environment=NM_ONLINE_TIMEOUT=20`。

### 2.3 历史内核模块目录残留（低）

`/lib/modules/` 下除 `7.3.6-m10` 外还有官方镜像自带的 `6.12-rockchip`。
`uname -r` 不会用到它，但会误导排查、也可能让 `depmod -a` 扫到无关符号。
下一次构建 rootfs 时建议在 `build_rootfs.py` 里剔除，或在镜像发布前手工清理。

### 2.4 公开镜像的凭据状态（开源前必须处理）

- `/etc/shadow` 里 `m10` 有可登录口令哈希（测试密码），`root` 为 `!*`；
- `sshd_config.d/30-m10.conf`：`PasswordAuthentication yes`、`PermitRootLogin prohibit-password`；
- `/home/m10/.ssh` 与 `/root/.ssh` **都没有 SSH 公钥登录文件**，也没有私钥；
- `/home/m10` 无 `.bash_history`，`/var/lib/m10-backups`、位置缓存、`M10-audio-test.wav` 都不在镜像里
  （最后一个与 INSTALL 文档“桌面已放入测试音频”的说法不符——那是设备运行时的状态，不是镜像）。
- 结论：没有私钥泄漏，但**镜像自带一个已知测试口令且允许密码登录**。公开二进制前应按
  `ADAPTATION-TODO` 的计划改成首次登录设密码，或至少在发布说明里写清楚。

> 2026-11-30 更新：当前 `tools/build_rootfs.py` 已改为生成随机密码、
> `chage -d 0` 强制首次登录修改，并锁定 root；上面记录的是历史交付镜像。

## 3. 核对方法（可复现）

```sh
gzip -dc m10-mobian/artifacts/mobian-m10-rootfs.img.gz > /tmp/rootfs.img
debugfs -R 'cat /etc/eben-m10-build-id' /tmp/rootfs.img
debugfs -R 'dump /boot/vmlinuz-m10 /tmp/vmlinuz-m10' /tmp/rootfs.img
sha256sum /tmp/vmlinuz-m10 m10-mobian/artifacts/boot-daily-storage-v3/Image   # 应相同
debugfs -R 'ls -l /etc/systemd/system/multi-user.target.wants' /tmp/rootfs.img
```

只读打开，不需要 root、不需要挂载，也不会改动镜像；但解压需要约 8 GiB 临时空间。
