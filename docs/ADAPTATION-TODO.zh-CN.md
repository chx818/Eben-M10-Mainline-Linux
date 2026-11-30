# E人E本 M10：当前状态与后续适配计划

更新：2026-11-28。旧文档中包含多轮实验状态，当前以本文件及 analysis 下的实机记录为准。

## 已完成

- Mobian 13 Phosh 已从 eMMC userdata 根分区启动，根分区约 54GiB、可用约 48GiB。
- 电脑本地已保存 PMOS 完整 boot/system 和实际配置模块备份，已校验；不以平板双系统为目标。
- 沿用已验证的屏幕、触摸、Wacom、Panfrost、USB-A 板级支持；用户反馈 Mobian 动画比 PMOS 流畅。
- Mobian 的 systemd、SSH/RNDIS/ACM 服务、首启守护已配置，硬件看门狗确认后正常停用。
- 屏幕键盘已通过重启后自动启动检查；LIS3DH 已改为 polling，实际旋转方向仍需用户复测。
- 墙充拔插掉回 2W 已定位并修入内核 #10，物理拔插记录确认 DCP 恢复、输入上限恢复 2A。
  Gemini 的充电限流模块未更换。详见 CHARGING-HOTPLUG.zh-CN.md。
- WSL 内已实际删除约 12GiB 冗余构建产物、缓存和校验副本，保留当前内核输出及所有回退文件。

## 尚未完成的 11 类适配

| 优先级 | 项目 | 剩余工作与边界 |
|---|---|---|
| 高 | USB 数据重连与网络启动 | Windows RNDIS/COM3 拔插后稳定性仍待单独验证；Mobian 的 networkd-wait-online 启动超时也需收尾。**2026-11-29 离线核对镜像发现真凶候选**：Mobian 自带的 `mobile-usb-gadget.service`（1d6b:0104 + ECM）与本项目的 `m10-usb-gadget.service`（0525:a4a2 + RNDIS/ACM）都建 `/sys/kernel/config/usb_gadget/g1`、都 `WantedBy=multi-user.target` 且互不相序，谁先跑谁决定本次开机的 USB 形态。已在 overlay 中用 `ConditionPathExists=!/etc/eben-m10-rootfs` 跳过 Mobian 的两个通用单元，并给 M10 脚本加了外部 gadget 保护；同时补了 networkd wait-online 的 `--any --timeout=30` drop-in。判别方法与验收矩阵见 [USB-DATA-RECONNECT.zh-CN.md](USB-DATA-RECONNECT.zh-CN.md)，镜像内容核对见 [IMAGE-AUDIT.zh-CN.md](IMAGE-AUDIT.zh-CN.md)。**全部未上机。** |
| 高 | 手机式电源管理 | cpuidle、runtime PM、PSCI 深睡、PMIC 休眠供电、必要唤醒源、看门狗避让及外设恢复未完整验收。目前仍禁用未验证的系统休眠；息屏不代表深睡。2026-11-29 静态核对确认交付内核 `CONFIG_SUSPEND`/`CONFIG_CPU_IDLE` 均未开启、DTB 中 `regulator-state-mem` 为 0 处、电源键 `wakeup-source` 已在交付 DTB 中；第一步是先加配置再逐路加休眠供电，见 [MOBILE-POWER.zh-CN.md](MOBILE-POWER.zh-CN.md)。 |
| 高 | 充电完整周期及温控 | 本次已完成墙充识别、限流和物理拔插修复。仍需电脑 SDP/CDP 实机分型复测、充满截止、温度限流、插电使用及充放电长测。 |
| 中 | 电池电量准确性 | 2026-11-30 用户观察：Mobian 当前显示 100%，但 Android 同刻值未知。代码仍读取 BQ27542，未做校准/写入学习参数；此前曾出现 Android UI 100% 而 BQ 原始 SOC 约 80% 的口径差。需真实充放电、电流和容量数据，不靠写校准值硬凑百分比。 |
| 中低 | 音频完善 | 用户确认正常播放音频没有爆音，仅偶尔单独“啪”一下，影响较小，降为后续观察项，不阻塞日用。原因尚未确定；耳机、麦克风、插拔检测及路由仍待验收。测试音频在 ~/Music/M10-audio-test.wav。 |
| 低，按要求暂停 | 摄像头 | IMX258/GC2375、ISP、曝光和 DW9714 有独立实验；画质、对焦、自动控制及桌面应用未交付，暂不继续。 |
| 已完成 | GPS | Mobian 及完整本地镜像已启用 UART3、gpsd 和服务控制供电；室外 3D 定位（最多 15 颗可见/6 颗参与，1 m 精度）、时间辅助帧、GeoClue `/run/gps-nmea.sock` 与 `gpsd.socket` 按需上电/退出断电均已实测。网络 A-GPS/SUPL 星历未实现（可选）。源码包已导出并重建验证。 |
| 低 | 内置 Wi-Fi/蓝牙 | 仍未确定硬件是否实装。外接 RT3370 已可用，不能据此宣称内置无线已适配。 |
| 低 | 震动 | 原厂有节点，主线尚未整合及实测。 |
| 中，后置 | 视频与内存带宽 | VPU/RKVDEC 应用衔接、DMC 策略和测量待做；不照搬原厂频率表，不把调高时钟当成默认解法。2026-11-29 实测：Firefox 弹幕页面一段窗口 53 fps，另一段弹幕密集/加载阶段只有 9–22 fps，此时合成器 CPU 仅 2–9%，瓶颈在浏览器侧；强制 GPU WebRender 无效已回滚。内核无 `CONFIG_VIDEO_ROCKCHIP_VDEC`，480p 走软解。见 [PERFORMANCE.zh-CN.md](PERFORMANCE.zh-CN.md)。 |
| 中，后置 | 手写及桌面性能 | 在 Mobian 上重测 Rnote 首笔、拖动/压感和应用体验。当前已明显流畅，先保持显示时钟和线性输出基线，出现具体问题后再测量优化。2026-11-29 已把“感知”换成数字：Adw 列表滚动 51.6→57.6 fps（丢帧 7.5%→0.3%），导航转场 43.2→46.7 fps（仍丢 15%）；已安装 `m10-perf-tune`（A72 1008 MHz 底 + GPU 800 MHz 底）。详见 [PERFORMANCE.zh-CN.md](PERFORMANCE.zh-CN.md)。 |

本机没有 TF 卡槽，不安排 TF 适配。USB-A 已有实物枚举及收发依据，不为网卡专项长测阻塞其他工作。
自动旋转、笔操作可与下一轮 USB 验证一起补齐；正常音频播放已获用户确认，偶发“啪”声保留观察。

## 推荐推进顺序

0. ~~（2026-11-29 阻塞项）恢复 WSL 编译环境~~ **已完成**：依赖已装、`linux-7.3.6` + `out-wifi-candidate`
   已重建并成功编译出 `7.3.6-m10` 内核（Image + 20 模块，0 error）。详见 `BUILD-ENV.zh-CN.md` 第 0 节。
1. 固化 #10 交付包，完成 USB 数据拔插及网络启动收尾，补齐旋转、笔和外放的 Mobian 人工验收。
2. 手机式电源管理：先验证运行态省电和可恢复的挂起，再启用自动休眠策略。
3. 充电、热管理和电量准确性。偶发“啪”声只做后续观察；若频率或影响增加再提高优先级。
4. GPS、内置无线硬件确认、震动及视频/手写优化；相机继续暂停。

## 交付和电脑空间收尾

- 2026-11-28 已将 #10 充电修复和 GPS DT/服务统一合入主安装包；重新刷入也会启用 GPS。独立候选和旧 boot 备份仍保留。
- 2026-11-29 已执行旧镜像清理：165 个文件、14.86GiB，F: 可用空间 31.13→46.00GiB，
  记录见 `m10-mainline/analysis/cleanup-executed-20261129.json`。
  同时修正了 `tools/cleanup-obsolete.ps1`：项目从旧 Windows 路径迁到 F: 后，
  计划文件里的绝对路径需要先映射回当前工作区，否则会误报“超出项目范围”。
- WSL 内曾删除约 12GiB（见 analysis/cleanup-result.json），当时记录“保留当前内核输出及所有移植源码”。
  2026-11-29 复检与此不符：`$M10_BUILD_DIR`、`$M10_BUILD_DIR`
  以及 `linux-7.3.6` 源码树均已不存在。用户已确认原因：**整个项目是从另一台电脑搬到本机的**，
  本机的 Debian WSL 从来没有安装过这套构建环境，不是清理误删。
  影响与恢复方式见 `BUILD-ENV.zh-CN.md`，本文件不再沿用“源码及 out-wifi-candidate 保留”的说法。
- Debian `ext4.vhdx` 文件长度此前记录约 78.16GiB；2026-11-29 实测为 16.63GiB
  （虚拟容量 1007GiB、内部已用约 13GiB），说明宿主文件已收缩过或旧记录值有误，暂无需再压缩。
  内部删除不等于宿主文件收缩；工具为 tools/compact-wsl-debian.ps1，操作说明见 INSTALL.zh-CN.md。
- fstrim 报告中的约 982GiB 包含虚拟磁盘的巨大未分配范围，不能当作实际释放量。


GPS 详情见 GPS-MOBIAN.zh-CN.md；可公开的 GPS 集成源码位于 ../packages/gps/，不是整机完整内核对应源码发行。


2026-11-28 用户范围更新：不继续地图/GeoClue整合，gpsd开箱即用即可。
北斗报文已有实机依据；新增A-GNSS待办：原厂TD1030 HAL有SUPL与辅助数据注入线索，
但原厂缺supl-client，Mobian尚未实现厂商协议注入。先确认协议、数据服务及固件支持，
不通过去掉gpsd -b或写入猜测命令伪装启用。详见 GPS-AGNSS-NOTES.zh-CN.md。

2026-11-28 最新GPS更新：已获得3D定位（最多15颗可见、6颗参与），
时间辅助实机ACK、GeoClue NMEA Socket 与 gpsd.socket 按需上电/用完自动断电、
本地上次位置缓存（`/var/lib/gpsd/last_fix.json`）及双注入均已在实机验证通过，
并同步合入本地完整 rootfs 镜像与公开 GPS 源码包（公开包不含设备位置缓存）。
按用户范围停止完整SUPL深挖，LNA未发现独立使能遗漏。

2026-11-28 日用文件系统已完成：#14保留HID/UAS，补齐exFAT/NTFS3/MBR/UTF-8及FUSE2库等；
内核与树内模块配套编译，修复#11旧模块BTF不匹配导致的网卡回归；
九项临时镜像挂载读写测试通过，SSH/无线正常，首启确认完成、看门狗inactive。
完整本地boot/rootfs及公开配置同步，详见FILESYSTEMS.zh-CN.md。
外接UAS/键鼠未作实物验收，USB数据拔插问题仍单独保留，GPS定位不因本次改动重复宣称验收。

## 2026-11-29 接手复检（DSH 会话）

已核对：Codex 会话记录（`rollout-2026-11-25T17-10-08-…jsonl`，2026-11-28 17:14 收尾）、
四个 Gemini/Antigravity 轨迹库（2026-11-27～11-28）、`m10-mainline/live`、`m10-mobian/analysis`
的实机日志，以及本文件所记状态。结论与动作如下：

1. **交付物完好**：`artifacts/mobian-m10-boot.img` 与 `mobian-m10-rootfs.img.gz` 的
   长度和 SHA256 与 `artifacts/install-manifest.json` 完全一致（2026-11-29 逐字节复算）。
   `artifacts/boot-daily-storage-v3/` 里的 Image、config、Module.symvers、模块包、DTB 也都在。
2. **电脑空间**：旧镜像清理已执行（见“交付和电脑空间收尾”），F: 可用 31.13→46.00GiB。
3. **编译环境缺失**：WSL 里已没有内核源码树和两个组装目录，交叉工具链与
   bc/bison/flex/libssl-dev/libelf-dev/dwarves/dtc/qemu-user-static 均未安装，
   且本会话的 `sudo` 需要密码，无法自行 `apt install`。
   因此**本轮不能重编内核、不能重打 rootfs**；恢复步骤见 `BUILD-ENV.zh-CN.md`。
4. **实机不在线**：`adb devices` 为空，`172.16.42.1`（RNDIS）与 `$M10_HOST`（无线）均不可达，
   设备管理器里没有 Rockchip/RNDIS 设备。
   所以 USB 数据拔插、休眠、充电长测、旋转/笔复测等实机项本轮无法推进，
   也不会被记为“已验证”。
5. **离线可做且已做**：清理与路径修正、交付包校验、编译环境缺口文档化、
   公开包复核（`public/m10-mobian-gps` 39 项、`public/m10-mobian-storage` 5 项
   SHA256 自校验全部通过；未发现私钥、口令或设备位置缓存）。
   离线还能继续做的：文档与脚本一致性检查、把“换内核时必须同批替换模块”等约束固化成脚本。
6. **因此本轮的接手顺位**：先恢复编译环境（需用户一次 root 安装）→ 插上平板做 USB 数据重连与
   旋转/笔/外放验收 → 再进电源管理与充电长测。GPS、相机、无线硬件确认按原优先级后排。
7. **离线深挖（2026-11-29 下午）**：
   - USB 掉线：PMOS 时期的 `m10-usb-link-watch` / `m10-usb-recover` 源码本来就在仓库里，
     已按 systemd 方式移植到 `overlay/`（3 个新文件，`sh -n`/`bash -n` 通过），
     下一步只需刷入或手工安装后做插拔矩阵；原因判别清单见 [USB-DATA-RECONNECT.zh-CN.md](USB-DATA-RECONNECT.zh-CN.md)。
   - 电源/休眠：直接解析了交付 DTB（509 节点）和交付 config，确认 `CONFIG_SUSPEND`、
     `CONFIG_CPU_IDLE` 未开启、`regulator-state-mem` 0 处、电源键 `wakeup-source` 已存在，
     并把“先配置、后设备树、最后策略”的第一步写进
     [MOBILE-POWER.zh-CN.md](MOBILE-POWER.zh-CN.md)。
   - 这两项都不需要新证据就能推进到“可编译/可真机试”的状态，但最终仍以实机验收为准。
   - 镜像内容核对（`debugfs` 只读打开交付 rootfs）：`/boot/vmlinuz-m10` 与
     `artifacts/boot-daily-storage-v3/Image` **逐字节一致**，`/boot/rk3399-m10.dtb` 与交付 DTB 一致，
     build-id 与 `install-manifest.json` 一致；同时发现 Mobian 自带 gadget 与本项目抢 `g1`
     （见 USB 一节）、两套 wait-online 同时启用、`/lib/modules` 残留 `6.12-rockchip`、
     镜像带可登录测试口令且 `PasswordAuthentication yes`。详见 [IMAGE-AUDIT.zh-CN.md](IMAGE-AUDIT.zh-CN.md)。
8. **性能（2026-11-29 下午，实机 SSH）**：第一次做了客观帧率测量（`drm_vblank_event_delivered`
   + 自建 Adw 基准），复现了“一级流畅、二级开始掉帧、三级最卡”。
   已安装并启用 `m10-perf-tune`（A72 `schedutil` 最低 1008 MHz、GPU 最低 800 MHz）：
   列表滚动 51.6→57.6 fps、丢帧 7.5%→0.3%；导航转场 43.2→46.7 fps，仍丢约 15%。
   转场剩余成本已排除 CPU/GPU 频率、GTK 渲染器；关动画后掉帧降到 3.5%。
   另发现 `WLR_DRM_NO_MODIFIERS=1` 写在 `/etc/environment.d/`，但 phoc 由 greetd 直接启动、
   **不读 environment.d，该变量实际未生效**——显示基线其实是带 modifiers 跑的。
   测量与实验矩阵见 [PERFORMANCE.zh-CN.md](PERFORMANCE.zh-CN.md)。
9. **中文输入法（2026-11-29 实机定位）**：英文输入流畅，切拼音后 OSK 进程 `phosh-osk-stevia`
   持续 100%+ CPU、帧间隔出现 43–184 ms，且**没有词库**（下一个声母会直接提交上一个字）。
   证据：Stevia 0.58 自定义构建 + in-process uim（Debian uim 1.9.6），默认 IM 是 `py`，
   但 GNOME 输入源是 `('ibus','uim:cn')`（uim 没有 `cn` 这个 IM）；
   日志每次按键都在报 `Didn't find our IM`、`action_anthy_utf8_direct` 缺失、
   `uim_helper_send_message(): Broken pipe`，且没有 `uim-helper-server` 进程。
   判断是输入法装配问题，不是渲染/内存问题；修法与风险见 PERFORMANCE 文档 5.2 节。
   另：内存实测 3.9 GiB 总量、2.6 GiB 可用、内存 PSI 为 0、zram 1.9 GiB 仅用约 150 MiB，
   当前不是瓶颈；`gnome-software`/`fwupd`/`kdeconnectd` 等常驻服务可考虑后续裁剪。
10. **全量性能体检（2026-11-29）**：DRAM 实测 `sclk_ddrc = 856 MHz`（DPLL → `sclk_ddrc`），
   不是 200/400 MHz 的保守档；理论带宽约 13.7 GB/s，单线程 memcpy 3.4 GB/s 属 CPU 上限，
   因此**内存频率不是当前帧率瓶颈**；`CONFIG_ARM_RK3399_DMC_DEVFREQ` 未编入只影响省电（不能降频）。
   其余：eMMC direct read 179 MB/s、ext4 relatime、温度 35→47 °C 未触发降频、启动 6.8 s、
   空闲 CPU 100% idle、空闲时仍有约 20 fps 的持续重绘（待查是哪个客户端）。
   完整表格与优先级见 [PERFORMANCE.zh-CN.md](PERFORMANCE.zh-CN.md) 第 6 节。

11. **原厂 Android 性能策略已反推（2026-11-29）**：从 `resource.img` 提取出原厂 DTB
    （`rockchip,rk3399-m10`），结合原厂 4.4.83 dmesg 与 `system.img` 得到完整策略：
   - CPU：A53 216–1416 MHz、A72 216–**1992** MHz（PVTM 选压），EAS + schedtune boost，cpuidle menu；
   - DMC：devfreq 开启，DFI 计数 + `system-status-freq`（正常 416/视频 666/…），
     并用 `vop-bw-dmc-freq` 按**显示带宽需求**把 DDR 拉到 856 MHz；OPP 最高到 1056；
   - GPU：Mali kbase devfreq + simple power model，参与 IPA 功耗分配；
   - 温控：IPA（power_allocator），sustainable-power≈1000，trip 50/65/95 °C；
   - VPU：`rkvdec` + `vpu_service` 都开且带 IOMMU；
   - eMMC：HS400 Enhanced Strobe（**2026-11-29 已实机验证并落到 combined5/6，见第 12 条**）。
   主线差距与可落地项：~~`CONFIG_CPU_IDLE`+PSCI cpuidle~~（已完成，见第 12 条）、
   `CONFIG_ARM_RK3399_DMC_DEVFREQ`+DMC/DFI DT（源码里 `rk3399_dmc.c` 在，依赖 trust 的 SIP 能力）、
   ~~`CONFIG_VIDEO_ROCKCHIP_VDEC`~~（已完成，源码里有 `rockchip,rk3399-vdec` 绑定）、
   温控切 `power_allocator`（需先补 ENERGY_MODEL 系数）、~~eMMC 试 HS400 ES~~（已完成）。
   **AFBC 按用户已实测结论排除**（恢复后花屏/黑屏，不再作为候选）。
   完整数据见 [STOCK-PERF-POLICY.zh-CN.md](STOCK-PERF-POLICY.zh-CN.md)。

12. **2026-11-29 晚 内核第一批实验（已实机验证）**：恢复编译环境后做了受控刷写实验，
    产物与流程见 [KERNEL-TESTS.zh-CN.md](KERNEL-TESTS.zh-CN.md)：
    - 根因：自编内核“起不来”实际是 initramfs 首启守护缺少 `EBEN_M10_BOOT_FALLBACK` 驱动
      （守护要读 `/sys/bus/platform/devices/m10-boot-fallback/mode`），不是 cpuidle/rkvdec；
    - 修复后 `guardfix` 启动成功，Image 大小与交付 #14 相同；
    - `cpuidle` 变体实机验证：`psci_idle` 的 WFI/cpu-sleep/cluster-sleep 三态全部启用，
      静置 30 s 里 cluster-sleep 驻留约 23 s，可正常唤醒；
    - `combined3` = 交付基线 + cpuidle + rkvdec + 树内功放 + **VOP dual-DSI swap 补丁**，
      已启动成功且实屏确认左右半屏正常；
    - `combined4` = combined3 + **RT5651 `LOUT DIFF` 补丁**（新增 `scripts/prepare/prepare_rt5651.py`）：
      修复后 `m10-audio-defaults` 由 failed 变 active，PipeWire 播放测试音正常、用户确认外放有声；
    - `combined5-hs400` = combined4 + **eMMC HS400 ES**（新增 `scripts/prepare/prepare_hs400.py`，重建 DTB）：
      A/B 实测顺序读 155→223–242 MB/s、写 93→136–165 MB/s，压力下无 MMC/EXT4 错误；
    - `combined6-hs400` = 再开 **`CONFIG_NO_HZ_IDLE` + `CPU_IDLE_GOV_MENU/TEO`**：
      45 s 空闲窗口 cluster-sleep 占比 79%（ladder）→ 94%（menu）；`m10-perf-tune` 已固化 menu；
      当前设备运行该内核（Image sha `a7c44eae…`，25 个模块，HS400 ES）；
    - 另验证 **rkvdec 用户态**：GStreamer `v4l2slh264dec` 720p 硬解 524 ms vs 软解 954 ms（≈1.8×）；
      Firefox 不走 GStreamer，网页视频暂不受益；
    - 教训：重编内核必须同时应用 `prepare_kernel` / `prepare_iommu` / `prepare_boot_fallback` /
      `add_early_trace` / `prepare_display_swap` / `prepare_rt5651` **六个**脚本
      （HS400/NO_HZ/tickless 为可选性能项），只对齐 config 会漏掉板级补丁
      （分别导致：过不了首启守护、显示左右对调、外放无声）；
    - 设备/本地都保留了交付 boot 与模块目录回退备份，回退命令见文档第 7 节。
    - **combined7/8（2026-11-29 22:20）**：补上**第 7 个必做补丁** PHY 充电通知
      （`kernel/phy-rockchip-inno-usb2-charger.c`）——缺它 extcon 不发布 DCP，
      `eben-m10-rk818-monitor` 会把输入限流停在 450 mA，墙充只有 ~2 W；
      修复后墙充实测 DCP=1、ilim=2 A、净充电 +0.7 A（约 8–10 W）。
      另加 **A72 1.992 GHz OPP**（`scripts/prepare/prepare_a72_1992.py`，1.30 V，负载实测可达 1.992 GHz）。
      当前设备运行 **combined8-hs400**（Image sha `e2e0f552…`，boot sha `db7caa60…`，25 模块）；
      交付内核补丁/配置/DTB/ramdisk/rootfs 与当前版本做了逐项审计，未再发现丢失项；
      仍未做：DMC（trust SIP，高风险）、suspend/S2（配置根本没有 `CONFIG_SUSPEND`）、温控 IPA。
下一步：cpuidle 长时待机耗电实测、DMC（需单独验证 trust SIP，风险高）、
    suspend/S2 评估、温控 IPA（需先补 ENERGY_MODEL 系数）。
