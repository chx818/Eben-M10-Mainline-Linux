# M10 USB 调试链路（RNDIS/ACM）掉线分析

2026-11-29。本文只讨论 **Micro-USB 调试链路**（`fe800000.usb`，dwc3 peripheral，RNDIS + ACM），
不涉及独立 USB-A 口的主机功能。结论分两部分：已经做了什么、以及**必须上机才能判别**的部分。

## 1. 现状机制

- 交付 DTB：`fe800000.usb` = `okay`、`dr_mode = "peripheral"`、只挂 `usb2-phy`、`maximum-speed = "high-speed"`；
  `fe900000.usb`（OTG）为 `disabled`；USB-A 走 `usb@fe380000` 的 EHCI/OHCI（`okay`）。
- Mobian 侧只有一次性服务 [`m10-usb-gadget`](../overlay/usr/libexec/m10-usb-gadget)：
  configfs 建 `g1`（VID/PID `0525:a4a2`、RNDIS + ACM、固定 MAC、Microsoft OS 描述符），
  等待 `/sys/class/udc/fe800000.usb` 后写入 UDC 绑定；**已绑定则直接 `exit 0`**，
  之后没有任何进程再关心链路状态。
- 网络由 systemd-networkd 的 `20-m10-usb.network` 负责：`usb0` 固定 `172.16.42.1/24` + 内置 DHCP。
  也就是说“USB 掉线后网络没回来”可能只是 gadget 没重新枚举，而不是地址配置丢了。

## 2. 历史证据：PMOS 上早就解决过同一个问题

PMOS 时代已经部署并实机跑通过一套“有界重连”机制，源码就在本仓库：

| 文件 | 作用 |
|---|---|
| [`pmos/device-eben-m10/m10-usb-link-watch`](../pmos/device-eben-m10/m10-usb-link-watch) | 2 秒轮询 UDC 状态与 extcon；仅在“数据线在位且 20 秒未 configured”时重绑，最多 3 次、间隔 60 秒 |
| [`pmos/device-eben-m10/m10-usb-recover`](../pmos/device-eben-m10/m10-usb-recover) | 只对已配置的 `g1` 做 UDC 解绑/重绑，不重启、不切换角色 |
| `analysis/usb-recovery-deployment.json` | 部署记录：`M10 USB link watch start uptime=123; no reboot actions`、`state=configured` |
| `analysis/usb-rebind-20261126-193542.json` | 无物理拔线、仅 gadget 重绑后 SSH 恢复的记录 |

关键设计约束（PMOS 版本已经踩过）：**不把“没插数据线”当故障**、**不因掉线重启整机**、
**不把 extcon 的充电类型判断塞进重连逻辑**（2026-11-27 的 2W 充电修复动过同一颗 PHY，
两件事必须解耦）。

## 3. 本次移植到 Mobian（已完成，未上机验证）

| 新文件 | 说明 |
|---|---|
| `overlay/usr/libexec/m10-usb-link-watch` | 上面 watch 的 systemd 版；extcon 改为按内容自动识别（`grep '^USB='`），不依赖 `extcon0` 命名 |
| `overlay/usr/libexec/m10-usb-recover` | 同上；重绑后调用 `networkctl reconfigure usb0`，不再自己写死地址 |
| `overlay/etc/systemd/system/m10-usb-link-watch.service` | `After=m10-usb-gadget.service systemd-networkd.service`、`Restart=always` |

两个脚本已通过 `sh -n` 与 `bash -n` 语法检查（2026-11-29）。
`build_rootfs.py` 会把 `overlay/` 整个铺进 rootfs，并对 `usr/libexec/*` 统一置 0755，
所以下一次构建会带上这些文件；但 systemd 不会因为文件存在就自启，
**还需要 `systemctl enable m10-usb-link-watch`（或在构建脚本里补 `multi-user.target.wants` 链接）**。
现有 `mobian-m10-rootfs.img.gz` 里没有这三个文件、也没有启用，镜像未重建前不要以为已经生效。

在没有重建 rootfs 的情况下，也可以先手工装到正在运行的平板上做验证：

```sh
# 在电脑上（平板已能 SSH）
scp m10-mobian/overlay/usr/libexec/m10-usb-link-watch m10-mobian/overlay/usr/libexec/m10-usb-recover \
    m10@172.16.42.1:/tmp/
scp m10-mobian/overlay/etc/systemd/system/m10-usb-link-watch.service \
    m10@172.16.42.1:/tmp/
# 在平板上（sudo）
sudo install -m 0755 /tmp/m10-usb-link-watch /tmp/m10-usb-recover /usr/libexec/
sudo install -m 0644 /tmp/m10-usb-link-watch.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now m10-usb-link-watch
journalctl -u m10-usb-link-watch -f
```

回退：`sudo systemctl disable --now m10-usb-link-watch && sudo rm /etc/systemd/system/m10-usb-link-watch.service /usr/libexec/m10-usb-{link-watch,recover}`。
它只会短暂断开调试链路，不影响显示、充电或声音；但**不要在刷机过程中启用**。

## 3.1 新发现（2026-11-29，来自镜像内检查）：两个 gadget 抢同一个 `g1`

用 `debugfs` 离线打开交付的 `mobian-m10-rootfs.img.gz` 后确认，镜像里同时启用了：

| 单元 | 它建什么 | 目标 |
|---|---|---|
| `mobile-usb-gadget.service`（Mobian 自带，`/usr/sbin/mobile-usb-gadget`） | VID:PID `1d6b:0104`、**ECM** 网卡、UDC 取 `ls /sys/class/udc` | `/sys/kernel/config/usb_gadget/g1` |
| `m10-usb-gadget.service`（本项目） | VID:PID `0525:a4a2`、**RNDIS + ACM**、固定 MAC | **同一个** `/sys/kernel/config/usb_gadget/g1` |

两个单元都是 `WantedBy=multi-user.target`，彼此没有 `After/Before`，**谁先跑谁决定本次开机的 USB 形态**：

- Mobian 的先跑：`g1` 变成 ECM、且已绑定 UDC；`m10-usb-gadget` 随后写 `idVendor` 会失败（已绑定的
  gadget 不允许改描述符），服务报错退出 → 主机看不到 RNDIS/COM，只剩 ECM 的 `10.66.0.1`；
- 本项目的先跑：Mobian 的脚本看到 `g1` 已存在就 `exit 0`，一切正常。

这正好解释“同一根线、同样的插拔，有时 COM3 回来、有时是未知设备”。另外
`mobile-usb-network-setup.service` 还会给 `usb0` 建一个 NetworkManager 配置（`10.66.0.1/24`），
与 networkd 的 `172.16.42.1/24` 冲突。

**已加入的修复（overlay，未上机）**：

- `overlay/etc/systemd/system/mobile-usb-gadget.service.d/50-m10.confonf`
- `overlay/etc/systemd/system/mobile-usb-network-setup.service.d/50-m10.confonf`

两者都用 `ConditionPathExists=!/etc/eben-m10-rootfs` —— 这个标记文件只在 M10 rootfs 上存在，
所以只在 M10 上跳过 Mobian 的通用实现，不修改上游单元。同时 `m10-usb-gadget` 增加了防御：
发现 `g1/idVendor` 不是 `0x0525` 时直接报错退出，不再把别人的 gadget 改到一半。

验证（上机后）：

```sh
systemctl show -p ConditionResult mobile-usb-gadget.service   # 期望 condition failed
systemctl status m10-usb-gadget.service                        # 期望 active (exited)
cat /sys/kernel/config/usb_gadget/g1/idVendor                  # 期望 0x0525
ls /sys/class/udc/fe800000.usb/state                           # configured（插线时）
nmcli -f NAME,DEVICE con show                                  # 不应出现 USB/10.66.0.1 配置
```

## 4. 仍需上机判别的原因（按可能性排序）

1. **gadget 抢 `g1`（见 3.1，已从镜像静态确认存在，修复待验证）**
   判别：`systemctl show -p ConditionResult mobile-usb-gadget.service`；`g1/idVendor` 是否恒为 `0x0525`；
   连续 10 次冷启动后 `ls /sys/class/udc/` 与 `g1` 配置是否一致。
2. **主机侧枚举失败**（Windows 描述符缓存或 OS 描述符握手问题）
   判别：插拔后看 `/sys/class/udc/fe800000.usb/state` 是否停在 `not attached`/`default`；
   Windows 设备管理器里是“未知 USB 设备(设备描述符请求失败)”还是重新出现 COM/RNDIS；
   换一台电脑/换 USB 口是否复现。若重绑 UDC 后立刻恢复 → 支持本假设。
3. **extcon/PHY 充电检测状态机与 OTG 会话互相干扰**（#10 修过同一颗 inno-usb2 PHY）
   判别：故障时读 `extcon` 的 `USB/SDP/CDP` 与 `BVALID` 中断计数，
   对比正常插拔；`dmesg` 里 phy 状态机是否又出现“检测中再次进入”的路径。
4. **dwc3 quirk 组合在复位后未恢复**（`dis_u2_susphy`、`dis_u2_freeclk` 等）
   判别：重绑前后读 `soft_connect`、`state`、`current_speed`；比较“软重绑”和“物理拔插”的差异。
5. **usb0 的 networkd 配置/用户态 DHCP 没有重新起来**（与 gadget 无关）
   判别：`networkctl status usb0`、`ip -4 addr show usb0`，若 gadget 已 `configured` 但没有地址 → 走这一支。

## 5. 验收矩阵（需要平板在线）

| 场景 | 次数 | 通过判据 |
|---|---|---|
| 物理插拔 Micro-USB | 10 | 每次 15 秒内恢复 `configured`，SSH 可用，不需要重启平板 |
| 冷启动后再插拔 | 3 | 同上；`m10-usb-link-watch.log` 无 3 次重绑耗尽 |
| 平板正在播放音频时插拔 | 3 | 音频不中断，RNDIS 恢复 |
| 同时接 USB-A 网卡 | 3 | 两个接口互不影响，`usb0` 与 `enx…` 同时可用 |
| 插墙充（只有电、无数据） | 3 | 不触发重绑（`data_cable=no`），充电功率不回落到 2W |
| 拔线静置 30 分钟 | 1 | 无重绑、无看门狗动作、耗电正常 |

## 6. 边界

- 本文不宣称 USB 数据重连已修复；在完成第 5 节之前，`ADAPTATION-TODO.zh-CN.md` 里该项仍算“待验证”。
- 重绑最多 3 次、间隔 60 秒，杜绝“无限重试把链路打崩”；日志上限 32KiB，全在 `/run`。
- 与充电的关系只共用 PHY，本方案不读写任何充电寄存器。
