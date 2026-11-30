# 原厂 Android 的性能策略（从原厂镜像反推）

2026-11-29。数据来源都是本仓库里的原厂材料，不是推测：

- 原厂 DTB：从 `resource.img` 偏移 2048 处提取（79,831 字节，FDT v17），
  内部 compatible 为 `rockchip,rk3399-m10` / `rockchip,rk3399`；
- 原厂内核日志：`dmesg.txt`（Linux 4.4.83，#566，2021-01-30 构建）；
- 原厂 system 分区：`system.img`（ext4，用 debugfs 只读查看）；
- 原厂属性：`props.txt`；设备树导出：`m10-mainline/analysis/stock-dt.json`、`hardware.json`。

## 1. CPU：OPP + EAS + schedtune

原厂 DTB 里有完整的 OPP 表（`opp-table0`=A53，`opp-table1`=A72）：

| 簇 | 频率点（MHz） |
|---|---|
| A53 ×4 | 216 / 312 / 408 / 600 / 816 / 1008 / 1200 / 1416 |
| A72 ×2 | 216 / 312 / 408 / 600 / 816 / 1008 / 1200 / 1416 / **1608 / 1800 / 1992** |

- A72 原厂最高到 **1992 MHz**（vendor OPP），主线/我们现在的配置只到 1800 MHz。
- 两簇都有 `nvmem-cells = cpu_leakage` + `rockchip,pvtm-*`：**按芯片漏电/PVTM 分档挑电压**，
  不是固定电压表。这是原厂能跑 1992 MHz 的基础，主线没有这套 PVTM 逻辑。
- 内核日志显示原厂启用了 `sched-energy-costs installed from DT`、`schedtune` 5 个 boost 组
  （top-app 等），也就是 **EAS + schedtune 提频**；cpuidle 用的是 `menu`。
- 原厂 init 里 `SELinux: Could not stat /sys/devices/system/cpu/cpufreq/interactive`，
  说明不是 `interactive` governor，而是 4.4 的 `sched` governor + schedtune boost。

对照主线：`schedutil` + 无 EAS（`CONFIG_ENERGY_MODEL` 未开）、无 schedtune、`CONFIG_CPU_IDLE` 未开。
这正是“列表滚动时 A72 停在 408 MHz”的结构性原因；我们已用 1008 MHz 底手动补上。

## 2. DMC（内存控制器）：原厂是开着的，而且和显示带宽联动

原厂 DTB `dmc` 节点：

```
compatible = "rockchip,rk3399-dmc";
devfreq-events = <&dfi>;                 // DFI 计数器（/dfi@ff630000 status okay）
auto-freq-en = <1>;  auto-min-freq = <328000>;   // 自动档最低 328 MHz
upthreshold = <15>; downdifferential = <12>;
system-status-freq = <状态, 频率 ...>;
vop-bw-dmc-freq   = <带宽下限, 带宽上限, DDR 频率 ...>;
```

- DMC OPP 表（`opp-table3`）：200 / 300 / 328 / 400 / 416 / 528 / 600 / 666 / 800 / 856 / **928 / 1056 MHz**。
- `system-status-freq` 把“系统状态”映射到 DDR 频率（正常 416、播放视频 666、某些状态 856 等）；
- **`vop-bw-dmc-freq` 是关键**：VOP（显示控制器）带宽需求超过阈值时直接要求 DDR 升到 856 MHz
  （`0x766..0xbc4` 及以上 → `0xd0fc0` = 856 MHz）。也就是原厂明确把“2K 显示扫描带宽”当作
  触发内存升频的条件——这正是我们 2K 屏 + 无 AFBC 合成时最吃的资源。
- 原厂日志同时显示 `rockchip-dmc dmc: unable to get devfreq-event device : dfi`、
  `fail to register notify to vop`，说明这版固件的 DMC 联动是**部分失效**的（DFI 与 VOP 通知都没接上），
  实际大概率在 `auto-min-freq` 328 MHz 与状态档之间切。

对照主线：`CONFIG_ARM_RK3399_DMC_DEVFREQ` 未编入，`sclk_ddrc` 固定 856 MHz。
**结论：我们的内存频率不是低档**（实测 856），原厂反而是会降到 328–416 省电、需要时再升。
所以“内存频率”不是我们卡顿的原因；真正缺的是 cpuidle（省电）和原厂的带宽联动策略。

## 3. GPU：kbase devfreq + 简单功耗模型

原厂 `/gpu@ff9a0000`：`arm,mali-midgard`（T860），OPP 200/300/400/600/800 MHz，
`mali-supply`、`power-off-delay-ms = 200`、`#cooling-cells = 2`，
并带 `power_model`（`arm,mali-simple-power-model`，给 IPA 算 GPU 功耗）。
原厂日志：`kbase_devfreq_init(); success initing power_model_simple`。
即：Mali kbase 自带 devfreq + cooling device，参与热管理。

对照主线：Panfrost + devfreq（同样 200–800 MHz），但 governor 只有 `simple_ondemand`，
没有功耗模型参与热策略；我们已把 `min_freq` 抬到 800 以掩盖 DVFS 迟滞。

## 4. 温控：IPA（power_allocator），三档 trip

原厂 `thermal-zones/soc-thermal`：`sustainable-power = 1000`（mW 量级）、
`polling-delay = 500 ms`、`polling-delay-passive = 20 ms`，trip：

| trip | 温度 | 类型 |
|---|---|---|
| trip-point@0 | 50 °C（0xc350） | passive |
| trip-point@1 | 65 °C（0xfde8） | passive（触发 3 个 cooling map） |
| soc-crit | 95 °C（0x17318） | critical |

cooling-maps 指向两个 cpufreq cooling device（A53/A72）与 GPU cooling device，
由 IPA 按功耗预算动态限频。`gpu-thermal` 只作为 GPU 功耗模型的温度输入。

对照主线：`CONFIG_THERMAL_GOV_STEP_WISE=y`，`CONFIG_THERMAL_GOV_POWER_ALLOCATOR` 未开，
所以我们现在是 step_wise（阈值式）而不是按功耗预算的 IPA。实测 47 °C 远未触限。

## 5. VPU：硬解是开着的

原厂 DTB：`/vpu_service@ff650000`（编码/解码）+ `/rkvdec@ff660000`（解码），
都带 IOMMU（`iommu_enabled = 1`），`rk-vcodec` 日志显示两个设备都 probe 成功。
Android 的 MediaCodec 走它们做 4K/1080p 硬解。

对照主线：`CONFIG_VIDEO_ROCKCHIP_VDEC` 未开 → 现在所有视频都是软解。
480p 软解没问题，但弹幕/高码率就会吃 CPU。这是“vpu 待办”的具体落点：
开 `CONFIG_VIDEO_ROCKCHIP_VDEC` + 用户态 VA-API/ffmpeg 支持。

## 6. 存储：原厂是 HS400 ES

原厂 dmesg：`mmc0: new HS400 Enhanced strobe MMC card`。
主线的 `rk3399-m10.dts` 目前只写：

```dts
&sdhci {
    /* Start at HS200, leaving HS400 training for later validation. */
    mmc-hs200-1_8v;
```

即为了求稳停在 HS200（实测 179 MB/s）。HS400 ES 理论上能到 ~300 MB/s，
属于“改 DT 就能试”的项目（需要 `mmc-hs400-1_8v` + `mmc-hs400-enhanced-strobe`，
并且要实机验证训练稳定）。

## 7. 原厂策略小结与对主线的映射

| 原厂做法 | 主线现状 | 差距性质 |
|---|---|---|
| EAS + schedtune 提频 | schedutil，无 EAS/schedtune | 结构性；用最低频底缓解 |
| cpuidle menu | `CONFIG_CPU_IDLE` 未开 | 编内核即可补，省电项 |
| DMC DVFS（328–856，VOP 带宽联动） | DMC 关闭，固定 856 | 需驱动+DT+trust SMC；性能上无损失，省电有损失 |
| GPU devfreq + 功耗模型 + IPA | Panfrost devfreq，无功耗模型 | 可用 simple_ondemand 近似 |
| IPA 温控（50/65/95 °C） | step_wise | 可切 power_allocator |
| rkvdec 硬解 | 未编入 | 需内核配置 + 用户态 |
| eMMC HS400 ES | HS200 | 改 DT 可试 |
| A72 1992 MHz（PVTM 选压） | 1800 MHz（标准 opp） | 不建议照搬，需要 PVTM |

## 8. 关于 AFBC（按用户要求排除）

原厂开启 AFBC 压缩扫描输出（省带宽），但本项目在 2026-11-26 的实测里，
一旦恢复 AFBC 就出现**花屏/黑屏**（`DISPLAY-USB-FAULT.zh-CN.md` 20:21、20:38 两段），
用户为此折腾了一晚。**因此 AFBC 不再作为优化候选**，也不再用 `WLR_DRM_NO_MODIFIERS`
做实验；当前显示保持现状即可。

另外要注意：现在 Mobian 会话里 `WLR_DRM_NO_MODIFIERS=1` 写在 `/etc/environment.d/`，
但 phoc 由 greetd 直接启动、不读 environment.d，**这个变量实际没生效**。
也就是说现在跑的是“带 modifiers”的状态，而且显示正常——正好说明“AFBC 会炸”是特定配置下的问题，
不是所有 modifier 都炸；但既然现状稳定，就不去动它。
