# E人E本 M10 移动设备电源与休眠要求

2026-11-26。用户明确要求按手机/移动平板的使用方式设计。
先完成系统整合及 eMMC 首启保护，再独立测试休眠；本文件是验收要求，不代表已实现。

## 日常行为

- 短按电源键立即锁屏、熄屏；可靠挂起通过后进入挂起。
  唤醒时显示锁屏，不能因短按直接关机。长按显示关机/重启菜单，
  并实测 Phosh、elogind 和内核输入事件的责任划分，避免重复处理同一个按键。
- 电池供电默认以约60秒无操作作为熄屏锁屏起点，锁屏后约15秒尝试挂起；
  时间作为可调整的初始方案，保留播放、下载等合理的应用持锁。
- 插电也允许正常熄屏锁屏，不因插线永久保持唤醒。
  SSH/串口调试通过明确、可见且可撤销的 inhibitor 或调试开关阻止挂起。
  不把“有一根 USB 线”自动视作一直不能睡。
- 深睡唤醒源默认仅电源键，必要的充电/PMIC事件逐项验证后加入。
  不默认允许触摸、Wacom、ADC其它按键、USB网卡远程唤醒。
- 正常待机应能保持会话并在唤醒后恢复桌面、输入、USB和声音，
  不采用关机代替挂起，不在未验证前启用定时自动深睡。

## 当前代码与硬件边界

正式 `kernel/full.config` 目前明确关闭 CONFIG_SUSPEND。
当前整合候选的实际 `.config` 还关闭了 CONFIG_CPU_IDLE；
CPUFreq 已启用 schedutil、PSCI 固件和通用电源域支持已编入，
这些不能替代 cpuidle 状态驻留和实际待机功耗验收。
启动参数还保留 `clk_ignore_unused pd_ignore_unused regulator_ignore_unused`，
用于早期固件交接求稳；后续需逐项查清缺少的消费者与依赖，
分开撤销这些调试保留项并回归显示/输入/USB，不把它们永久留作省电方案。
电源键在 `gpio_keys/power`，需要声明 `wakeup-source` 并实测整条唤醒链；
设备树声明本身不证明原厂固件、PSCI、GPIO中断和供电状态都支持深睡唤醒。

不能把 `mem` 字样直接等同于 S2RAM。测试时读取 `/sys/power/state` 与
`/sys/power/mem_sleep`，记录实际选择及平台固件能力，再选择可工作的状态。
若仅 s2idle 可用，明确记录其功耗与限制，不冒称已达到深睡。

RK3399 外部硬件看门狗在正常挂起期间的行为须结合驱动与时钟实际验证，
不能只根据平时约21秒超时推断。首启验收期禁止自动挂起；
成功确认后须核对 watchdog inactive，再开放日常挂起策略。
禁止用一直喂狗、不断定时唤醒来掩盖正常待机的看门狗配置问题。

## 后续实机验收顺序

1. 先核对固件/PSCI、RTC闹钟和候选唤醒源，只读记录电池、电流、温度基线。
2. 保持 RAM 测试和原厂回退路径；先单测显示熄屏/亮屏，再测试内核设备挂起阶段。
3. 在确认可用的 RTC 定时唤醒和故障回退下，短时测试 s2idle/深睡。
   用户态定时器在挂起时不运行，不能作为唯一“超时保护”。
真正唤醒链失败仍可能需要用户按键，不宣称看门狗能覆盖所有睡死情形。
4. 电源键唤醒、RTC回退分别通过后，验证双DSI/PWM、FT5822、Wacom、
   USB gadget、独立USB-A和功放均能恢复；功放在无播放/挂起时关闭。
5. 重复挂起/唤醒至少十次，核对无意外重启、误唤醒、USB失联或输入坐标错误。
6. 测量较长待机的电流/耗电与温度，再启用上述空闲策略，并复核调试锁和应用持锁。

测试结果与生产默认策略分开记录；相机、无线模块和网卡长期稳定性继续后置。

## 硬件低功耗的独立工作项

- 运行态：启用/验证 cpuidle 与 PSCI CPU_SUSPEND 后测状态驻留，
  核对大小核调频、Panfrost runtime PM、屏幕/USB/音频消费者和 SoC 电源域空闲状态。
  不以把所有设备锁到最低频率替代动态电源管理。
- 内存与核心：验证原厂 trust 的 PSCI SYSTEM_SUSPEND 能力及实际恢复，
  再确认 CPU/集群下电、DDR 自刷新和 PMIC SLEEP 联动。
  原厂 `/rockchip-suspend` 使用 `rockchip,pm-rk3399` 与 `0xfe` 等私有配置，
  保留作参考；不向未知固件盲发私有 SMC，也不刷写 trust 来试错。
- 供电：RK818 原厂各路 regulator-state-mem 已导出为只读对照记录，
  逐路核对主线驱动 suspend 操作、实际消费者、唤醒所需供电和保留电压。
  特别保护 DDR 和必要的 PMU/IO 域；外置 SYR827/SYR828 还需核对 VSEL 与 SLEEP 接线。
  不直接删除全部 always-on，也不把原厂“休眠关”解释为“运行时可以随意断电”。
- 当前 dw_wdt 源码的 suspend 回调会保存寄存器并关闭 pclk/clk，
  resume 回调恢复寄存器并喂狗，所以“休眠21秒必然重启”不是已证实的结论。
  日常设计仍保持首启验收后明确停狗，以便后续测量和策略清晰。

源码对照证据：`analysis/mobile-power-source-review.json`、
`artifacts/integrated-candidate/config`。候选电源键已声明 wakeup-source，
CONFIG_SUSPEND 与 CONFIG_CPU_IDLE 暂不在首启保护测试中打开。

## 2026-11-29 静态核对（交付内核 #14）

对**实际交付物**做了只读核对，不是从源码推测：

`m10-mobian/artifacts/boot-daily-storage-v3/config`：

| 配置 | 值 | 含义 |
|---|---|---|
| `CONFIG_SUSPEND` | **未设置** | `/sys/power/state` 里没有 `mem`，当前根本无法请求挂起 |
| `CONFIG_CPU_IDLE` | **未设置** | 运行态连 WFI 之外的 idle 状态都没有，省电只能靠调频 |
| `CONFIG_PM`、`CONFIG_PM_GENERIC_DOMAINS(_OF)` | y | 电源域与 runtime PM 框架在 |
| `CONFIG_ARM_PSCI_FW` | y | PSCI 固件接口在 |
| `CONFIG_ARCH_SUSPEND_POSSIBLE` | y | 架构允许挂起 |
| `CONFIG_DW_WATCHDOG` / `CONFIG_WATCHDOG_NOWAYOUT` | y / 未设置 | 看门狗可停，停狗后不会自动重启 |
| `CONFIG_RTC_HCTOSYS` / `CONFIG_RTC_SYSTOHC` | y / 未设置 | 有 `rtc0` 可做唤醒兜底 |
| `CONFIG_ARM_RK3399_DMC_DEVFREQ` | 未设置 | DMC 不参与调频，内存带宽固定 |

`m10-mobian/artifacts/boot-daily-storage-v3/rk3399-m10-mobian-gps.dtb`（509 个节点）：

- `wakeup-source` 出现 2 处：`gpio-keys/power`（来自 `rk3399-m10-integrated.dts`）与 PMIC 节点。
  本文件此前“电源键还没加 wakeup-source”的说法对**交付 DTB 已不成立**，已在此更正。
- `regulator-state-mem` 出现 **0 次**：RK818 的 15 路 regulator 和外部 SYR827/SYR828 全部仍是
  `regulator-always-on` / `regulator-boot-on`，休眠时没有任何额外断电规则。
- `cpu-idle-states` 挂在全部 6 个 CPU 节点上、`psci` 节点存在——但这些只是 DT 描述，
  驱动没编进内核（见上表）就不会生效。
- USB：`fe800000.usb` 为 `peripheral`（调试口），`fe900000.usb` 为 `disabled`，
  `fe380000` 的 EHCI/OHCI 为 `okay`（USB-A）。

### 结论与第一步

1. **先决条件是内核配置，不是设备树。** 在 `CONFIG_SUSPEND` 编进来之前，改
   `regulator-state-mem`、改唤醒源都不会有任何效果，也无从测量。
2. 第一步实验的最小配置增量（在已验证配置上叠加，不整份替换）：

```
CONFIG_SUSPEND=y
CONFIG_CPU_IDLE=y
CONFIG_ARM_PSCI_CPUIDLE=y
CONFIG_PM_DEBUG=y
```

   `CONFIG_PM_DEBUG` 只用于实验期读 `/sys/power/pm_test`（先 `freezer`/`devices` 逐级，
   最后才 `mem`），正式交付前应关掉。`CONFIG_ARM_PSCI_CPUIDLE` 在 arm64 上依赖
   `CONFIG_CPU_IDLE`，用 `make olddefconfig` 确认符号名后再编译。
3. 第二步才是设备树：先只给 `vcc_ddr`、`vcc_1v8` 加 `regulator-state-mem { regulator-on-in-suspend; }`，
   其余保持现状；确认 DDR 自刷新与唤醒恢复后，再逐路（触摸/DVP/编码器等）加
   `regulator-off-in-suspend`。**不照抄原厂 15 路一次性切**，也不动 `trust.img`
   或发 `rockchip,pm-rk3399` 私有 SMC。
4. 测量与回退判据（每次都记录）：`cat /sys/power/state`、`cat /sys/power/mem_sleep`、
   挂起前后 `dmesg | grep -i -E 'suspend|resume|pm:'`、`cat /sys/class/watchdog/watchdog0/state`、
   唤醒后 `uptime` 与 `boot_id` 不变（证明没重启）。首启保护期内保持看门狗停用与 15 分钟回退不变。
5. 自动休眠策略（elogind/Phosh 的 60秒熄屏+15秒挂起）在“手动挂起 10 次全部唤醒成功”之前不启用。

