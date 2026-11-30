# M10 内核实验记录（2026-11-29）

本文件记录在恢复好编译环境后，对主线内核做的第一批受控实验、根因和当前设备状态。
所有刷写都只写 **boot 分区** 与 `/lib/modules/7.3.6-m10`，从未触碰 uboot/trust/resource/
recovery/system/userdata 分区；每次刷写前都有 32 MiB boot 备份和模块目录备份。

## 1. 变体矩阵

| 变体 | 配置增量 | 结果 |
|---|---|---|
| `baseline`（交付 #14） | — | 已知可启动，作为回退基准 |
| `repro14` | 同 #14 配置重编 | **失败**：进 recovery（根因见第 2 节） |
| `guardfix` | + `EBEN_M10_BOOT_FALLBACK`、`M10_EARLY_TRACE` | **启动成功** |
| `cpuidle` | guardfix + `CPU_IDLE`、`ARM_PSCI_CPUIDLE` | **启动成功**，PSCI idle 三态全部可用 |
| `vdec` | guardfix + `VIDEO_ROCKCHIP_VDEC=m` | 构建完成（功能在 combined 中验证） |
| `combined` | guardfix + cpuidle + rkvdec | **启动成功**，`/dev/video0` 出现 |
| `combined2` | combined + `SND_SOC_SIMPLE_AMPLIFIER=m`（树内功放驱动） | 启动成功，但显示左右半屏对调（缺 VOP swap 补丁） |
| `combined3` | combined2 + `m10-vop-data-swap.patch`（`prepare_display_swap.py`） | **启动成功，显示正常；当前设备运行此版** |

产物在 `artifacts/kernel-tests/<变体>/`：`config`、`Image`、`modules.tar.gz`、
`<变体>-boot.img`、`manifest.json`、`build.log`。

## 2. 根因：“自编内核启动失败”其实不是内核问题

用带持久化日志的 initramfs（把启动日志写到 boot 分区尾部再读回）抓到：

```
M10_DEBUG_INIT_REACHED
M10 boot-mode interface unavailable or unexpected mode
M10 Mobian startup failed: guard did not start
```

- 内核正常启动到了 initramfs；
- initramfs 里的首启守护 `m10-boot-guard start` 需要
  `/sys/bus/platform/devices/m10-boot-fallback/mode`（由 `kernel/m10-boot-fallback.c` 提供），
  该驱动未编入 → 守护拒绝启动并按设计回到原厂 recovery；
- 所以 batch1/repro14 的“起不来”与 cpuidle、rkvdec 都无关，纯粹是缺这个本地驱动。

修复：`scripts/prepare/prepare_boot_fallback.py` + `scripts/prepare/add_early_trace.py` 打进源码树，
配置补 `CONFIG_EBEN_M10_BOOT_FALLBACK=y`、`CONFIG_M10_EARLY_TRACE=y`
（即与交付 #14 的 config 完全一致）。修复后 Image 大小与交付 #14 相同（22,724,616 B）。

## 3. cpuidle 实测（combined2，已运行）

- 驱动 `psci_idle`，状态：`WFI` / `cpu-sleep` / `cluster-sleep`，全部 `disable=0`；
- 静置 30 秒驻留增量（cpu0）：`cpu-sleep +5.0 s`、`cluster-sleep +23.0 s`，
  即绝大多数空闲时间真的进入了 cluster 级掉电状态，且能正常唤醒；
- 空闲后温度：CPU 约 41–47 °C、GPU 约 43–48 °C，看门狗 inactive，Wi-Fi/RNDIS 正常；
- 尚未做长时功耗与音频/唤醒回归，属于下一步验收项。

## 4. rkvdec 实测

- `rockchip_vdec` 及依赖（`v4l2-mem2mem`、`v4l2_h264`、`v4l2_vp9`、videobuf2 系列）已加载；
- 启动日志出现 `ff650000.video-codec` / `ff660000.video-codec` 注册，`/dev/video0` 存在；
- 用户态解码（ffmpeg/VA-API/播放器）尚需接入与验收，本次只验证驱动可用。

## 5. 功放模块

交付环境原来用 Gemini 在树外构建的 `snd-soc-simple-amplifier.ko`（与 #14 的 BTF 绑定）。
新内核启用树内 `CONFIG_SND_SOC_SIMPLE_AMPLIFIER=m` 后，模块与内核配套、
`speaker-amplifier` 平台设备成功绑定，ALSA 声卡 `Eben-M10-RT5651` 正常枚举。

## 6. 当前设备状态（2026-11-29 19:56，combined3）

- 运行 `combined2`：`Image` 22,728,712 B，boot sha256
  `4797a70285452d33f60bd3212ae340f0985698457f8f9630e64a3c3cc347e392`，25 个模块；
- 入口：Wi-Fi `$M10_HOST`、USB RNDIS `172.16.42.1`（同一套 SSH 凭据）；
- 设备内回退备份：`/var/lib/m10-backups/kernel-tests/boot-baseline.img`（32 MiB，sha256
  `ad466387…ae2fb2ee` = 交付 boot）与 `modules-baseline.tar.gz`；
- 本地回退备份：`_handoff/boot-before-perf-batch1.img`（同哈希）。

## 7. 刷写/回退流程（脚本在 `_handoff`，未入库）

- 刷写：`python _handoff/run_variant.py <tag> <boot.img> <modules.tar.gz>`；
  流程为：SSH 校验设备备份 → 上传并校验 → `dd` 写 boot → 回读校验 → 换模块并 `depmod`
  → 重启 → 等待**新的 boot_id**（避免把重启前的连接误判为成功）。
- 失败自动回退：等待 recovery adb（先 `adb root`）→ 写回 baseline boot → 挂载 userdata
  换回 baseline 模块 → `adb reboot`。注意：从 recovery 回系统必须用 `adb reboot`，
  `busybox reboot` 会再次回到 recovery。
- 手动回退（设备能 SSH 时）：
  ```sh
  sudo dd if=/var/lib/m10-backups/kernel-tests/boot-baseline.img of=/dev/mmcblk0p6 bs=1M conv=fsync
  sudo tar -xzf /var/lib/m10-backups/kernel-tests/modules-baseline.tar.gz -C /lib/modules
  sudo reboot
  ```

## 8. 下一步

1. cpuidle 长时回归：待机耗电、音频、USB、显示唤醒；必要时只用 `cpu-sleep`（去掉 cluster）做对照；
2. rkvdec 用户态：ffmpeg/VA-API 硬解验证与播放器接入；
3. 温控 IPA（需先开 `ENERGY_MODEL`，rk3399 主线没有 EMC 表，需评估）；
4. eMMC HS400 ES（只改 DT，单独一版验证）；
5. DMC devfreq（`rk3399_dmc.c` 已在源码里，但依赖 trust 的 DDR SIP；必须单独一版 + 回退）；
6. AFBC 继续排除（用户实测花屏）。

## 9. 2026-11-29 晚：左右半屏对调复现与修复（combined3）

用户反馈 combined2 上“屏幕从中间对半错位”老问题复现。排查结论与历史修复完全一致：

- 交付 #14 的 `Image` 二进制里含字符串 `eben,dsi-data01-swap`，说明交付内核编入了
  `scripts/prepare/prepare_display_swap.py` 应用的 VOP 补丁；而我们的 repro14/combined2 没有该补丁；
- 该补丁做两件事：VOP 驱动在每次 modeset 时，若 DT 有 `eben,dsi-data01-swap` 属性
  （`rk3399-m10-full.dts` 里已有），就把 VOPB `SYS_CTRL` 的 bit17（`data01_swap`）置位；
- 历史修复路径（Codex/Gemini 那晚）：先用调试模块 `m10-display-swap.c` 在运行时置 bit17
  验证有效（触摸坐标始终正常，说明是双 DSI 通道输出左右交换），再通过 DTS 属性 + 驱动补丁持久化；
  时钟部分（CPLL 800 MHz → FRAC 246 MHz 的 `assigned-clocks`）此前已在 DTS 里。

修复动作：对源码树补跑 `prepare_display_swap.py`，重建 `combined3` 并刷入。验证：

- `VOPB SYS_CTRL = 0x20829808`，bit17 = 1；
- 用户实屏确认“左右半屏正常了”；
- cpuidle（psci_idle 三态）、rkvdec（`/dev/video0`）、树内功放、Wi-Fi/RNDIS、看门狗均正常。

当前设备：`combined3`。校验值：
- 内核 `Image` sha256 = `d92841c406fa53766a139a0171d361fb5c88b9c4a4e5ec37b06361f6f2bc6d4f`；
- boot 镜像 sha256 = `97a69b34044e4a1c4edfd0402bb400adf37664e3305d34786f5157134879e934`；
- boot 分区（镜像补齐到 32 MiB）sha256 = `0ca35c7eade742e866b56b8ebff117246870054df6374672fccc6eee5a8c9e97`，
  与设备 `/dev/mmcblk0p6` 实测一致；共 25 个模块。
今后任何重编内核都必须同时应用：`prepare_kernel.py`、`prepare_boot_fallback.py`、
`add_early_trace.py`、`prepare_display_swap.py`，否则分别会失去面板/触摸支持、无法过首启守护、显示左右对调。

## 10. 教训：交付内核是“补丁集合”，不是单纯 config

本项目的板级支持有 4 处不在上游/不在 config 里的本地补丁：

1. `prepare_kernel.py`：面板驱动、Wacom、FT5822、RK818、看门狗回退、RK818 监视器；
2. `prepare_iommu.py`（由 1 调用）：VOP IOMMU 陈旧 fault 复位；
3. `prepare_boot_fallback.py` + `add_early_trace.py`：首启守护要用的 reboot-mode 接口与早期 trace；
4. `prepare_display_swap.py`：双 DSI `data01_swap`。

重建环境时必须按顺序全部应用，并与交付 `config` 对齐；只比 config 会漏掉这些。

## 11. 2026-11-29 20:40：外放无声复现与修复（combined4）

用户反馈 combined3 上“本来正常的声音没了”。排查结果：**还是补丁集合问题**。

- 交付 #14 的 Image 里含 `LOUT DIFF Switch` 这个 RT5651 mixer 控件名，
  说明交付内核打了 RT5651 `RT5651_LOUT_CTRL2` bit15 的 `SOC_SINGLE` 补丁；
  我们的重建树里没有该补丁 → `amixer` 找不到控制项；
- Mobian 的 `/usr/libexec/m10-audio-defaults` 是 `set -e` 脚本，顺序里在
  `mix 'LOUT DIFF' on` 处失败后**直接退出**，后面的 `LOUT L/R on` 不再执行，
  于是外放被静音，`m10-audio-defaults.service` 显示 failed；
- 修复：新增 `scripts/prepare/prepare_rt5651.py`（幂等），在 `rt5651.c` 的 `/* OUTPUT Control */`
  后同时注册 `LOUT DIFF Switch`（与交付一致）和 `LOUT DIFF`（Mobian 脚本使用的短名），
  两者都映射 `RT5651_LOUT_CTRL2` bit15；
- 重建 `combined4` 后：`LOUT DIFF` 控件出现、`m10-audio-defaults.service` **active**、
  `LOUT L/R` 等路由全部执行；用 PipeWire 播放 3 秒 440 Hz 双声道测试音
  （`pw-play` 正常 drain，3.19 s）功放 enable GPIO 随 DAPM 开关，**用户确认听到声音**。

## 12. 重建内核必做清单（现已 6 项）

| # | 脚本 | 缺了会怎样 |
|---|---|---|
| 1 | `scripts/prepare/prepare_kernel.py`（内部调用 `prepare_iommu.py`） | 面板/Wacom/FT5822/RK818/看门狗/充电监视缺失，IOMMU 陈旧 fault |
| 2 | `scripts/prepare/prepare_boot_fallback.py` | 首启守护读不到 mode 接口 → 自动回 recovery |
| 3 | `scripts/prepare/add_early_trace.py` | 缺早期 trace（仅诊断用） |
| 4 | `scripts/prepare/prepare_display_swap.py` | 双 DSI 左右半屏对调 |
| 5 | `scripts/prepare/prepare_rt5651.py` | 外放无声（audio-defaults 失败） |
| 6 | 配置与交付 `config` 一致（`EBEN_M10_BOOT_FALLBACK`/`M10_EARLY_TRACE` 等） | 同上，且功能缺失 |

## 13. 当前设备状态（2026-11-29 20:44，combined4）

- 运行 `combined4`：交付基线 + cpuidle + rkvdec + 树内功放 + VOP swap + RT5651 LOUT DIFF；
- 内核 `Image` sha256 = `daf0498418ce9980a19422a94d9297e039043ee6b6a377bf88aaadc1401aa2d4`；
- boot 镜像 sha256 = `f2d66b4b01994ec05ffa42d115a991e581f18ec2d519d7f04b293baebb7b69b5`；
- boot 分区（补齐 32 MiB）sha256 = `11d9001236b87fc7b1143996006a99044b928e60376f54db39bae105996f25f4`，
  与 `/dev/mmcblk0p6` 实测一致；
- 25 个模块；cpuidle `psci_idle` 三态；`/dev/video0`（rkvdec）；显示 bit17=1；
  声卡 `Eben-M10-RT5651`、外放有声；Wi-Fi `$M10_HOST` 与 RNDIS `172.16.42.1` 正常；
  看门狗 inactive，已连续运行 37+ 分钟。
- 回退备份不变：设备 `/var/lib/m10-backups/kernel-tests/{boot-baseline.img,modules-baseline.tar.gz}`，
  本地 `_handoff/boot-before-perf-batch1.img`。

## 14. 2026-11-29 21:00：eMMC HS400 Enhanced Strobe（combined5-hs400，当前设备）

主线默认 HS200；原厂固件训练的是 HS400 ES。新增 `scripts/prepare/prepare_hs400.py`
（给 `rk3399-m10-full.dts` 追加 `mmc-hs400-1_8v` + `mmc-hs400-enhanced-strobe`），
重新编译 DTB 并用 `_handoff/pack_boot_with_dtb.py` 打进 boot 的 resource 分区。

同一台设备、同样 `dd bs=1M iflag=direct`、运行点相同（内核为 combined4）上的 A/B：

| 模式 | 顺序读 | 顺序写（64 MiB fsync） |
|---|---|---|
| HS200（交付默认） | 155 MB/s | 93 MB/s |
| **HS400 ES（本实验）** | **223–242 MB/s** | **136–165 MB/s** |

启动日志确认：`mmc0: new HS400 Enhanced strobe MMC card`、`Command Queue Engine enabled`；
2×1 GiB 直读 + 256 MiB 写入压力测试后 `dmesg` 无 MMC/I-O/EXT4 错误，rootfs 正常 rw。
收益约 +45% 顺序读、+50~75% 顺序写；对应用启动、升级、相机/视频缓存等 IO 路径有实际帮助。

当前设备运行 **combined5-hs400**：
- 内核 Image sha256（= combined4）= `daf0498418ce9980a19422a94d9297e039043ee6b6a377bf88aaadc1401aa2d4`；
- 新 DTB sha256 = `76f786cd0fa6082244fbbe34da81e2d95a27dc918e4236baab9f525da3dd45c9`；
- boot 镜像 sha256 = `2cfa36f05de7f8bd85548132743f8e73953a79cb4e7296854b10c97793883753`；
- boot 分区（补齐 32 MiB）sha256 = `683c3d0ac70c440535ba53924a5819d6d404d1b80738db20569ab7c8deefa4c9`，
  与 `/dev/mmcblk0p6` 实测一致；
- 25 个模块；cpuidle、rkvdec、外放、显示、Wi-Fi/RNDIS、看门狗全部正常。

注意：**换 DTB 必须重新打包 boot 的 resource**，只换 Image 不会改变已有 DTB。
`pack_boot_with_dtb.py` 会从源码树编译出的 DTB 生成 Rockchip resource 并重新打包。

## 15. 2026-11-29 21:20：tickless + cpuidle governor（combined6，当前设备）

原交付配置是 `# CONFIG_NO_HZ is not set`，cpuidle 只有 `ladder` 一个 governor；
ladder 对 biq.LITTLE + PSCI 深层状态的预测很保守。本实验打开：

```
CONFIG_NO_HZ_IDLE=y          # tickless idle
CONFIG_CPU_IDLE_GOV_MENU=y
CONFIG_CPU_IDLE_GOV_TEO=y
```

实测（同一小时、屏亮、桌面空闲，45 秒窗口、cpu0 驻留）：

| governor | cluster-sleep 占比 | 说明 |
|---|---|---|
| ladder（交付默认） | ~79%（60 s 窗口 47.4 s） | 只有这一档可用 |
| **menu（当前默认）** | **94%**（42.3/45 s） | 预测唤醒，空闲几乎全进 cluster-sleep |
| teo | 83%（37.5/45 s） | 也不错，但略逊于 menu |

`m10-perf-tune` 已加入 `echo menu > /sys/devices/system/cpu/cpuidle/current_governor`
（服务每次启动重放，重启后保持），并同步更新到 overlay。

## 16. rkvdec 用户态硬解验证（GStreamer）

- Mobian 已带 `gstreamer1.0-plugins-bad`，其中含 stateless 解码器：
  `v4l2slh264dec`、`v4l2slh265dec`、`v4l2slvp9dec`（对应 rkvdec 的 stateless V4L2 接口）；
- 720p H.264 5 秒测试片（libx264 生成）：
  - `v4l2slh264dec` 硬解：**524 ms**（~9.5× 实时）
  - `avdec_h264` 软解：**954 ms**（~5.2× 实时）
  - 硬件路径约快 1.8×，1080p/1440p 与省电收益会更大；
- 注意 Firefox 用自己的解码器，不走 GStreamer，所以网页视频/弹幕不会因此变快；
  Clapper/Totem 等 GStreamer 播放器会自动选中硬件解码（rank 257）。
- 为方便验证，设备上临时装了 `gstreamer1.0-tools`（`gst-launch-1.0`/`gst-inspect-1.0`，约 2 MB）。

## 17. 当前设备状态（2026-11-29 21:20，combined6-hs400）

- 运行 **combined6-hs400**：交付基线 + cpuidle(psci_idle) + tickless + menu governor
  + rkvdec + 树内功放 + VOP swap + RT5651 LOUT DIFF + eMMC HS400 ES；
- 内核 `Image` sha256 = `a7c44eaed974ca295d3718ced8ef63f81e7fa3889030b82cfe817b466e76f232`；
- DTB sha256 = `76f786cd0fa6082244fbbe34da81e2d95a27dc918e4236baab9f525da3dd45c9`；
- boot 镜像 sha256 = `7107c5d005a56fadad373880a7deb505c4726033f8ac9fc7e34ec0910e8cb5c9`；
- boot 分区（补齐 32 MiB）sha256 = `f0cfa179fa62750d72838f076361a267c7b9b3d11bfd7b7a802f5c2d9fd495c1`，
  与 `/dev/mmcblk0p6` 实测一致；
- 25 个模块；`mmc0: new HS400 Enhanced strobe`；VOPB `SYS_CTRL=0x20829808`；
- cpuidle `psci_idle`、governor `menu`、30 s 空闲 cluster-sleep 占比 ~91%；
- 声卡 `Eben-M10-RT5651`、`m10-audio-defaults` active、外放测试音正常；
- `/dev/video0`（rkvdec）、GStreamer 硬解正常；Wi-Fi/RNDIS、看门狗 inactive。

## 18. 本轮仍未做 / 不建议急做的项目

- **DMC devfreq**：主线 `rk3399_dmc` 需要 trust 侧 DDR SIP 与完整 timing 参数，出错会死机；
  要单独做一版、必须带回退，收益主要是待机功耗。
- **温控 IPA**：需要 `CONFIG_ENERGY_MODEL` + CPU 节点 `dynamic-power-coefficient`，
  主线 rk3399 dtsi 没有这些系数；现在 `step_wise` + 低温（空闲 37–39 °C）足够用。
- **suspend/S2**：RK3399 主线 S2 支持有限，风险高，留给后续专门评估。

## 19. 2026-11-29 22:10：墙充只有 2W —— 漏掉的第 7 个补丁（PHY 充电通知）

**现象**：用户反馈本机墙充功率掉到 ~2 W（正常应 ~10 W / 随后 ~8 W）。

**根因**：重编内核时漏了 `CHARGING-HOTPLUG.zh-CN.md` 记录的那个修复——
`kernel/0001-phy-rockchip-usb2-publish-completed-charger-notification.patch`
（实现在 `kernel/phy-rockchip-inno-usb2-charger.c`）。Gemini 的充电模块
`eben_m10-rk818-monitor.ko`（每次构建都在，desc: *Eben M10 RK818 USB power monitor and
extcon input current policy*）本身没丢，它只是按 extcon 类型设置输入限流：

- extcon 发布 DCP → `input_current_limit = 2 000 000 µA`；
- 其余 → 450 mA（≈ 2 W 的根源）。

PHY 状态机在 BC1.2 检测期间收到第二次 bvalid 事件时会提前锁存 `vbus_attached`，
完成检测后**不再发布 DCP**，于是限流停在 450 mA。修复只允许 `notify_charger` 为真时锁存。
交付内核 #10+ 都有这个补丁；我们重建时只跑了 `prepare_kernel` 等六个脚本，漏了它。

**修复与验证（combined7/8）**：
- 把 `m10-mobian/kernel/phy-rockchip-inno-usb2-charger.c` 覆盖回源码树重建（PHY 是 builtin，
  Image 变化，配置不变）；
- 用 dwc3 unbind/bind 模拟“拔插”：修复后 `DCP=1` 一直发布、`input_current_limit=2 A`、
  电池净充电电流 **+753…+776 mA**；修复前该场景会退回 450 mA；
- 用户插墙充后实测：`DCP=1`、`ilim=2 A`、稳态 **+699…+729 mA** 净充电、电压缓升
  （≈2.8 W 进电池 + 系统功耗，对应墙端 ~8 W）；开机瞬间有一次短暂 Discharging 属正常。
- 充电模块日志：`M10 RK818 USB power monitor registered; online=1 ilim_idx=7`（7=2 A 档）。

**教训**：PHY 补丁同样属于“重建必做”，现共 **7 项**（见第 12 节补充表）。

## 20. 2026-11-29 22:20：最终的“交付内核 ↔ 当前内核”全量对照审计

### 内核补丁（用交付 Image 里的特征字符串逐项核对）

| 补丁 | 交付 #14 | combined8 | 备注 |
|---|---|---|---|
| VOP dual-DSI swap (`eben,dsi-data01-swap`) | ✓ | ✓ | 显示左右正常 |
| RT5651 `LOUT DIFF` | ✓ | ✓ | 外放有声 |
| RK818 保留固件充电设置 (`preserve-boot-charger-settings`) | ✓ | ✓ | DT 属性与驱动都在 |
| 看门狗回退 (`watchdog-fallback-normal`) | ✓ | ✓ | 日志出现 volatile fallback 行 |
| M10 面板驱动 (`eben,m10-panel`) | ✓ | ✓ | |
| Wacom / FT5822 | ✓ | ✓ | |
| 首启守护接口 (`eben,m10-boot-fallback`) | ✓ | ✓ | guard 正常 |
| 早期 trace (`M10_EARLY_TRACE`) | ✓ | ✓ | 仅诊断 |
| **PHY 充电通知（第 7 个）** | ✓ | ✓（新补） | 本次修复 2 W 问题 |
| IOMMU 陈旧 fault 复位 | ✓ | ✓ | `M10: initial MMU bank 0 status` 打印 |

### 配置 / DTB / rootfs

- 配置：交付 config 与 combined8 config 的差异**只有**本轮有意新增项
  （`CPU_IDLE/PSCI_CPUIDLE/NO_HZ_IDLE/MENU/TEO/VIDEO_ROCKCHIP_VDEC/SND_SOC_SIMPLE_AMPLIFIER`）；
- DTB：交付 DTB 与当前 HS400 DTB 反编译后**只差** `mmc-hs400-1_8v` 和
  `mmc-hs400-enhanced-strobe` 两条属性（其余 3581 行完全一致）；
- ramdisk：直接沿用交付 boot 的 initramfs（打包器逐字节校验未变）；
- rootfs：对照交付镜像，`/etc/systemd`、`modules-load.d`、`udev/rules.d`、`NetworkManager`、
  `/usr/libexec/m10-*` 等关键文件 sha256 全部一致；差异仅限预期项（`/lib/modules` 换成本内核
  模块集、`m10-perf-tune` 增加 cpuidle governor、临时安装 `gstreamer1.0-tools`），
  另有一处**交付前就存在**的镜像/设备漂移（`/usr/libexec/m10-gnss-assist` 版本不同），
  与本轮内核工作无关。

### 结论

交付内核的板级补丁、配置、DTB、ramdisk 目前**没有发现其他丢失项**；本轮在此之上新增了
cpuidle/tickless、HS400、rkvdec、A72 1.992 GHz OPP。

## 21. A72 1.992 GHz（stock OPP 对齐，combined8）

原厂 DTB 的 A72 OPP 表最高 1992 MHz（最差漏电档 1.30 V），主线 `rk3399.dtsi` 只到 1.8 GHz。
新增 `scripts/prepare/prepare_a72_1992.py`（给 `cluster1_opp` 加 `opp1992`，1.30 V）。

实测（combined8）：`scaling_available_frequencies` 出现 1992000；两路 big-core 满载 30 s
时 cpu4 稳定在 1.992 GHz，温度 57.8 → 70 °C 线性上升，无 dmesg 报错、看门狗 inactive；
70/75 °C passive + 95 °C critical 的温控会按需降频。收益是 +10.7% 峰值单核性能（突发场景），
代价是高负载下更早触到 70 °C 降频；可用 `scaling_max_freq` 运行时回退到 1.8 GHz。

## 22. 仍未做（按风险排序）

1. **DMC/DDR devfreq**：当前 DDR 固定 856 MHz（`sclk_ddrc=856000000`，启动固件设定）。
   主线 `rk3399_dmc` 依赖 trust 的 DDR SIP 与完整 timing，出错会死机；收益是待机功耗而非性能。
2. **suspend/S2**：交付配置跟当前配置都**没有 `CONFIG_SUSPEND`**（`/sys/power/state` 为空），
   屏灭后系统仍全速空闲（cpuidle 只能降到 cluster-sleep）。开启需要 `CONFIG_SUSPEND` +
   Rockchip suspend 驱动，风险是唤醒失败；收益是待机耗电从“低压运行”降到接近 0。
3. **温控 IPA**：需要 `CONFIG_ENERGY_MODEL` 和 CPU `dynamic-power-coefficient` 系数（主线 dtsi 没有），
   现在 step_wise + 70/75 °C 被动降频，日常温度 37–40 °C，够用。
4. GPU 最低频策略（当前 m10-perf-tune 固定在 800 MHz 保险丝）没有调整，用户此前明确要求先不动频率旋钮。

## 23. 当前设备状态（2026-11-29 22:20，combined8-hs400）

- 交付基线 + cpuidle(psci_idle, menu) + tickless + rkvdec + 树内功放 + VOP swap +
  RT5651 LOUT DIFF + HS400 ES + PHY 充电通知 + A72 1.992 GHz；
- 内核 `Image` sha256 = `e2e0f5527f14c01776e8f589f68f58d504490861908234be052ed2d7b2efab4e`；
- DTB sha256 = `fae73c90ec85a55433d453c6bf2104804988662d4b539ec6994662af426c8645`；
- boot 镜像 sha256 = `db7caa6056ed3eb6df4e6d1ecbc222fbec169c66782a6a71b10cb2b1f2c3c8b8`；
- boot 分区（补齐 32 MiB）sha256 = 待本机实测填入，前值 `f0cfa179…`（combined6）；
- 25 个模块；HS400 Enhanced strobe；DCP=1 / ilim=2 A / 净充电 +0.7 A（墙充）；
  cpuidle governor `menu`；声卡/显示/rkvdec 正常；看门狗 inactive。

## 24. 2026-11-29 23:00：suspend 实验（combined9）——能睡，但唤不醒，已回退

按用户同意尝试 suspend。配置增量：`CONFIG_SUSPEND=y` + `CONFIG_PM_SLEEP_SMP=y`（可选
`freeze mem`，`mem_sleep = s2idle [deep]`）。

**能进**：
- `s2idle` 可进入（需先 detach USB gadget，否则 dwc3 报 `failed to suspend: error -11` 中断）；
- `deep`（PSCI SYSTEM_SUSPEND）也能进入——说明原厂 2021 trust 的 PSCI 系统挂起路径存在；
- 进入后 WiFi/SSH 全断，屏幕灭。

**唤不醒**（关键阻塞）：
- `gpio-keys` 的电源键中断（IRQ 68 "Power"）已注册为 wakeup source 且
  `/sys/devices/platform/gpio-keys/power/wakeup = enabled`，但按电源键 **s2idle 和 deep
  都无反应**；RTC 的 `/sys/class/rtc/rtc0/wakealarm` 不存在（rk808-rtc 没暴露 alarm 接口），
  也不能用 RTC 定时唤醒；只能长按电源键强制重启（共发生 3 次）。
- 本机是厂家 2021 的 ATF，唤醒源（PMU/GPIO 唤醒配置、RTC alarm 路由）没有按主线方式配置，
  主线也没有 vendor 的 rk3399 PM driver 去设置这些寄存器。

**处理**：回退到 `combined8-hs400`（**不带 CONFIG_SUSPEND**），并把 userspace 恢复原样：
`sleep.target / suspend.target / hibernate.target / hybrid-sleep.target` 重新 mask 成
`/dev/null`，删除 `/usr/lib/systemd/system-sleep/m10-usb-gadget` 临时钩子。
现在 `/sys/power/state` 为空（与原交付一致），不会发生“睡死”。
结论：**suspend 暂不可用**；要做需要先解决唤醒源（ATF/PMU 配置或 vendor PM 驱动），
属于下一步的独立课题。

## 25. 2026-11-29 23:05：从原厂 Android 抓 DDR（DMC）频率策略

用户问“内存频率策略能不能从原产 Android 抓”——可以，已经从原厂 `dtb_0.dtb`
（`_handoff/stockdtb/`）里完整还原。原厂 `dmc` 节点：

```
dmc {
    compatible = "rockchip,rk3399-dmc";
    devfreq-events = <&dfi>;                 // dfi@ff630000, rockchip,rk3399-dfi
    interrupts = <GIC_SPI 1 IRQ_TYPE_LEVEL_HIGH>;
    clocks = <&cru SCLK_DDRC>; clock-names = "dmc_clk";
    center-supply = <&rk818 DCDC_REG2>;      // 0.9V 档
    operating-points-v2 = <&ddr_opp_table>;  // opp-table3
    upthreshold = <15>;
    downdifferential = <12>;
    auto-min-freq = <328000>; auto-freq-en = <1>;
    system-status-freq = <
        1 416000,   8 856000,   2 328000,  0x20 666000,
        0x10 856000, 0x10000 856000, 0x2000 856000,
        0x1000 856000, 0xc00 856000, 0x4000 666000>;
    vop-bw-dmc-freq = <
        0 762 416000, 763 1893 416000, 1894 3012 856000, 3013 99999 856000>;
    vop-pn-msch-readlatency = <0 32 4 32>;
    ddr_timing = <&ddr_timing>;              // 见下
}
```

DDR OPP 表（opp-table3，电压全部 0.9V）：**启用 328 / 416 / 666 / 856 MHz**；
200/300/400/528/600/800/928/1056 MHz 均 `status="disabled"`。
`ddr_timing` 节点给出 DDR3 参数（ddr3_speed_bin=21、pd_idle/sr_idle/standby 均为 0、
ddr3_odt_dis_freq=666 MHz、phy/drv/odt 驱动强度等）。

主线对照：源码树里**已有** `drivers/devfreq/rk3399_dmc.c`（`CONFIG_ARM_RK3399_DMC_DEVFREQ`），
它同样通过 `ROCKCHIP_SIP_DRAM_FREQ` 这类 SMC 调 ATF 完成真正的 DDR timing 切换（timing 在
trust 里），所以**移植是可行的**，需要：
1. 配 `CONFIG_ARM_RK3399_DMC_DEVFREQ=m` + 依赖的 DFI event 驱动；
2. 在板级 DTS 加 `dfi@ff630000` 与 `dmc` 节点（`rockchip,pmu=<&pmugrf>`、`devfreq-events=<&dfi>`、
   `center-supply`、`operating-points-v2`，以及驱动要求的 `rockchip,pd-idle-ns` 等 ns 参数，
   可由原厂 `pd_idle/sr_idle=0` 等换算）；
3. 用原厂 OPP 电压（0.9V）与 328–856 MHz 频点，先做**单独立项的实验内核**（与当前内核解耦），
   启动后检查 `/sys/class/devfreq/dmc`、运行时频率变化、`sclk_ddrc` 与稳定性；出错会死机，
   必须有 boot 备份与 recovery 回退。
风险：SIP 返回值与 trust 版本不匹配会挂死；PD 电压/时序错配可能损坏数据。建议作为下一阶段
单独任务，而不是今晚顺手做。

## 26. 当前设备状态（2026-11-29 23:05，已回退 combined8-hs400）

- 内核：combined8-hs400（交付基线 + cpuidle/tickless + rkvdec + 功放 + 显示 swap +
  RT5651 LOUT DIFF + HS400 ES + PHY 充电通知 + A72 1.992 GHz），**无 CONFIG_SUSPEND**；
- boot 分区零填充后 sha256 = `353690795247f53e9ab02358286ccbad24ea4902ebfef1097614c2f8b7d6e2ce`
  （= combined8 镜像补齐 32 MiB，实测一致）；
- userspace：sleep/suspend 目标已重新 mask、临时 USB 睡眠钩子已删除，与原交付一致；
- 充电：DCP=1、`ilim=2 A`、`Charging +0.67 A`、电量 58%（墙充）；
- 其它：HS400 ES、A72 1.992 GHz、cpuidle governor menu、声卡/显示/rkvdec 正常、看门狗 inactive。
