# 独立 USB-A Host 与 Micro-USB 调试口

## 2026-11-26 16:33：USB-A 本阶段验收通过，网卡稳定性后置

用户明确适配重点是独立 USB-A 基本可用，停止进一步扩大网卡测试范围。
16:31 的最新复测已完成物理枚举、r8152 绑定、100Mbps 全双工协商、
DHCP 获取 `<lan-ip>/24` 以及网关 `<lan-gateway>` 的实际收发。
Micro-USB 调试同时保持 configured。网关 ping 3发2收，断链记录保留，
但不再以此阻塞 USB-A 基本 Host 验收及后续系统整合。
本次不需要手动复用 Android 地址，实际使用主线 DHCP 取得的租约。
已修正测试脚本固定 USB 总线编号的假设，改按 VID/PID 和控制器物理路径查找，
避免启动时 EHCI/OHCI 注册顺序改变造成误判。

16:32:19 已返回 Android、恢复原厂 recovery，六启动分区完整哈希通过。
最终证据：`analysis/usba-network-result.json`、
`analysis/usba-network-20261126-163014/`、
`analysis/usba-network-session-20261126-162944/result.json`、
`artifacts/usba-network/validation.json`。
正式系统合入 USB-A DT 和网卡配置仍属于下一步构建工作，r9 现有产物不变。

## 2026-11-26 16:25：RTL8152B 实物测试

USB-A 实际接入设备为 `0bda:8152`，产品名 `USB 10/100 LAN`，
挂在 `/sys/devices/platform/fe380000.usb/usb1/1-1`。
16:11 的原 native #5 实验已证明物理枚举，但其配置关闭了 USB 网卡驱动。

新增 `kernel/usb-a-network.config` 与 `tools/build_usba_network.py`，
从 native #5 独立复制构建目录，启用内建 USB_RTL8152 及 Kconfig 自动选择的依赖，
保留 DWC3 gadget 配置与已测 USB-A DT，不需要修改 Micro-USB 角色。
构建输出 `artifacts/usba-network/`，内核 `7.3.6-m10 #6`：

- Image SHA-256：`9e6b26f08840bd915c8b9a21842351c71f9d3bc6c61159287f71af65e6e864d1`
- 测试镜像 SHA-256：`6f509d4d8f93a0772dfbcc3b57fdd98a9ebf1931657fd336e1d9926c583634cf`
- 测试镜像：`artifacts/usba-network/android-usba-network.img`

`tools/run_usba_network_test.py` 执行可逆 recovery/RAM 测试，使用硬件看门狗、
240秒测试期限和单个恢复进程。实测 `r8152` 已绑定、创建 `eth0`，
日志为 `skip request firmware`，链路一度为 `carrier=1 / 100 / full`。
Micro-USB 同时 configured，看门狗 active；未挂载内部文件系统。

DHCP 使用 RAM 中的专用脚本，仅允许配置租约地址，不添加默认路由或改 DNS。
本轮三次 discover 无租约，未能进行网关通信测试。最后日志有三次 carrier off，
故尚未验收链路稳定性、数据收发与联网，也不能认定未获租约仅仅是没有 DHCP 服务。
返回 Android 后的只读调查同样观察到多次 carrier off/on，
需先核对网线、对端设备和供电等原因，不直接归因主线内核。
U盘/键鼠/热插拔/长时间负载尚未实测。

16:24:34 已返回 Android、恢复原厂 recovery，六启动分区完整哈希通过。
正式 r9 未改动。证据：
`analysis/usba-network-result.json`、
`analysis/usba-network-20261126-162243/`、
`analysis/usba-network-android-readonly.txt`、
`analysis/usba-network-session-20261126-162212/result.json`。

## 2026-11-26 16:09 用户澄清：目标是独立 USB-A

本机有独立USB-A口；用户要求使该口可接外设，不是在Micro-USB口做OTG。
此前按Micro-USB双角色/VBUS方案推进属于端口理解错误，以下旧OTG调查
只适用于调试口，不能再作为USB-A的实现路径，也不要求OTG转换线。

原厂运行DTB与Android GPIO读回确认：

- USB-A对应Host0候选：`fe380000` EHCI、`fe3a0000` OHCI，原厂均okay；
- 两者共用`u2phy0_host`，与DWC3的`u2phy0_otg`是同一PHY块的不同端口；
- 独立`vcc5v0_host`固定regulator由GPIO4_PD1高有效使能，
  原厂Android该脚为out hi。它不同于Micro-USB的RK818 OTG_SWITCH。
- Host1 EHCI/OHCI原厂disabled，本轮不启用。
- 原native内核早已包含EHCI/OHCI平台驱动，USB-A不需要为此改成DWC3双角色内核。

已新增独立`kernel/rk3399-m10-usba-test.dts`，复用已验证native #5，
按原厂接线启用Host0、Host PHY、GPIO供电；DWC3继续peripheral。
16:09实机确认两控制器驱动绑定、EHCI/OHCI root hub建立、
GPIO4_PD1 out hi、regulator enabled，且Micro-USB ACM/RNDIS并行configured。
尚需真实插入U盘/键盘确认物理外设枚举，控制器注册不等于接口已人工验收。

证据：`analysis/usb-a-stock-nodes.json`、`analysis/usba-initial.txt`、
`analysis/usba-result.json`、`artifacts/usba-experiment/build.json`。
当前为限时RAM实验，原厂recovery恢复待测试结束，实时以device-state为准。
外设观察程序只记录设备，不挂载U盘或写数据。

## 以下为此前 Micro-USB OTG 调查（与本阶段目标分开）

2026-11-26。原厂运行DTB、主线实验DTB和实际内核配置的只读对照，
见`analysis/usb-role-investigation.json`。

## 已核实

- 原厂使用`fe800000` DWC3，`dr_mode=otg`、`maximum-speed=high-speed`。
- 实际连接只引用USB2 PHY，没有启用USB3链路；不能从Type-C外形推断USB3可用。
- 原厂外部连接检测指向`usb2-phy@e450`，OTG子节点有
  `otg-bvalid`、`otg-id`、`linestate`中断。
- 原厂RK818设备树存在`boost_otg`和`otg_switch`；存在节点不等于实际供电链路已验收。
- 当前主线板级配置固定为peripheral，只保留USB2 PHY，供Windows ACM/RNDIS调试。
- 当前native内核只编入`CONFIG_USB_DWC3_GADGET`；
  DWC3 HOST/DUAL_ROLE、XHCI与USB_ROLE_SWITCH均未启用。
- 主线SoC基础DT已包含主要的DWC3低功耗quirk；
  不存在“原厂有全部quirk而主线完全没带”的简单差别。
- 15:53在Android、连接Windows电脑时只读确认：
  extcon `USB=1、USB_HOST=0、USB_VBUS_EN=0、SDP=1`；
  `boost_otg=enabled`、`otg_switch=disabled`。
  boost使能不等于接口正在输出VBUS，开关状态必须分别确认。
  证据`analysis/usb-otg-android-readonly.json`。

因此不能只把当前DT的peripheral改成otg就宣布能接U盘或键盘。
本轮没有切换USB角色、没有启用source VBUS，也没有写充电参数。

## 后续实现顺序

1. 单独构建双角色DWC3/XHCI候选，保留现有已验证镜像。
2. 按当前主线绑定配置USB2 PHY的ID/VBUS检测，
   查明RK818 boost/switch在本机的实际控制和互斥关系。
3. 角色切换前准备不依赖USB连接的限时回退，沿用已验证的原厂恢复路径。
4. 使用OTG转换线和键盘/U盘，测试Host枚举、插拔、回到Device模式；
   需要区分数据角色和供电角色，不能让电脑连接与VBUS输出策略冲突。

这一Micro-USB角色切换方向后置；独立USB-A验收不需要OTG适配器。
本机没有TF卡槽，仍不安排SD救援启动。

## 正在准备的独立候选

`kernel/usb-host-preparation.config`基于已测native配置启用DWC3_DUAL_ROLE、
USB_ROLE_SWITCH、XHCI、USB_STORAGE和USB_HID。
单独输出`artifacts/usb-host-preparation/`，生产r9和已测音频基线保持原样。
候选DT不包含相机节点，明确固定peripheral，也不添加未验收的VBUS供电节点。
这是先验证双角色内核不破坏当前调试链路，尚不是Host角色切换验收。

## 2026-11-26 16:00 候选实机首启

独立内核`7.3.6-m10 #1`已临时启动，DWC3设备模式为configured/high-speed，
ACM/RNDIS正常，内核中XHCI platform驱动已注册。
8MiB RAM网络传输SHA-256精确一致；没有挂载内部文件系统、没有加载相机模块。
Host枚举、真实角色切换和VBUS供电仍未测试。
证据：`analysis/usb-host-preparation-result.json`、
`analysis/usb-host-preparation-serial.txt`、
`analysis/usb-host-preparation-transfer.txt`。
恢复结果以`analysis/usb-host-startup-*/result.json`及实时device-state为准。

16:01:54已正常回Android并恢复原厂recovery，六启动分区哈希一致；
完整本轮结果：`analysis/usb-host-startup-20261126-155920/result.json`。
