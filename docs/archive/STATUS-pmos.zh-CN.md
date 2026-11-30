# E人E本 M10 当前进度

**VPLL整数246MHz实屏失败，已恢复200MHz：**
用户报告闪烁更严重且低亮也明显。已通过平板本地事务卸载临时时钟模块，
读回200MHz、watchdog inactive；没有重启或改CABC，没有刷写。
操作前亮度已被用户改到3，故未覆盖；后续只读看到用户又调到6，保持不动。
历史正常RAM日志也使用CPLL800→FRAC246，这反驳“分数分频单独就是根因”的断言；
整数路径也不能被认为天然可修复当前显示。
尚未取得恢复200后的视觉改善反馈，初始化/切频/面板恢复顺序仍待独立验证。
证据：`analysis/vpll-withdraw-latest.json`、
`analysis/flicker-baseline-comparison.json`。

**2026-11-26 23:04 VPLL整数分频对照已生效：**
用户反馈200MHz持久版本区别不大，要求尝试VPLL及核对DCS。
当前boot_id为`9f11ad64-09b0-4679-8086-c194adb4d069`，与上次记录不同；
不推测中间启动原因。没有更换当前swap-only boot，只在线加载时钟模块，
读回VPLL984MHz→DIV4 246MHz→VOP，无FRAC作为像素父节点，通道顺序保留。
只有屏幕原本已idle时请求亮屏，没有熄屏循环或重启图形。
守护确认由平板本地事务EXIT处理完成，watchdog inactive，不依赖SSH保持连接。
`51ff/5502/532c`及开关屏DCS负载对照原厂一致，未修改CABC。
**整数时钟和DCS一致都不能代替闪烁实屏验收**，等待高亮对照反馈。
证据：`analysis/vpll-integer-latest.json`、
`analysis/panel-stock-dcs-comparison.json`。

**2026-11-26 22:52 200MHz内核持久对照已启动：**
用户要求停止运行中切频，改为内核持久修复后重启。
候选`artifacts/boot-k7-swap-only/`直接从冻结r102 DTB只添加
`eben,dsi-data01-swap`，排序反编译逐行验证只有该属性变化，
没有新增像素时钟parent/rate分配。保留原有总线时钟声明。
内核复用通道修复二进制，因此uname仍为#8；**这不是此前带早期246MHz
设备树的组合**，它是独立拆分候选，不能因版本号相同而混用镜像。
仅boot写入并读回一致，停用m10-display-late，/boot同步，线性会话设置保留。
新boot_id为`64424f6c-9daf-44be-9131-aae70c2cf653`，
实际200MHz、内建bit17=1、modifier=0，没有三个临时显示模块，
无晚启动246MHz服务；手工首启确认后watchdog inactive。
当前亮度3/11。**等待用户确认画面、较高亮度闪烁与响应速度**，仍非完整验收。
证据：`analysis/swap-only-install-latest.json`、
`analysis/swap-only-firstboot-latest.json`。

**2026-11-26 22:10 用户确认响应速度恢复，转查高亮边缘闪烁：**
用户确认持久化/重启后响应恢复，但亮度较高时屏幕四周明显闪，
降低亮度后不明显；曾误调到0，后已自行恢复，无需再代调回亮度。
当前仍为同一#7 boot_id `e922e831-5f18-4def-a123-5c0fa97951ad`，
246MHz、bit17=1、线性modifier和看门狗inactive均确认。
满亮11/11时驱动报告实际PWM为24998/24998ns（100%），连续采样稳定；
用户自行调到3/11后实际2486/24998ns（约10%），未被工具覆盖。
原厂DT和当前DT均为25000ns周期。桌面自动亮度关闭，空闲变暗开启。
仅凭以上软件状态不能认定供电或面板根因，也不支持直接归因低频PWM。
证据：`analysis/brightness-flicker-20261126-221049/`。
后续固定非零亮度对照工具`tools/test_brightness_step.py`有120秒本地条件恢复，
不会触发熄屏、改频率或刷写；实屏结果需用户反馈。

**2026-11-26 21:54 #7启动后参数持久化，已重启验证：**
按用户要求保持#7、线性输出，不刷boot；部署default runlevel的
`m10-display-late`，等待图形active后恢复246MHz，并设置硬件和旧驱动缓存的bit17。
模块仅支持精确#7；实机BTF布局已核对，使用现有锁，不轮询重写。
当前会话成功加载后正常重启一次，新boot_id
`e922e831-5f18-4def-a123-5c0fa97951ad`。
新启动无需手工命令，自动得到DIV800MHz/FRAC246MHz、bit17=1、modifier=0，
缓存模块加载、服务started、看门狗inactive。
**用户尚未确认本次重启后的实屏和速度**，不声明卡顿已修复。
服务/模块在实机rootfs增量持久保存，冻结r102镜像尚未整合。
限制与停用办法见`DISPLAY-LATE-K7.zh-CN.md`。
证据：`analysis/display-late-deploy-latest.json`、
`analysis/display-late-reboot-latest.json`。

**2026-11-26 21:41 性能对照已切到运行中246MHz：**
用户指出COM3仍在，重新测试发现串口已能交互；通过串口认证安排USB-only重绑，
SSH恢复，无需用户拔线或重启。已修正串口工具对sudo包装提示的匹配。
基线在屏幕自动熄灭时采集：root为eMMC ext4，可用约2.7GiB、无swap使用，
温度约30°C，采样窗口无明显内存/I/O压力；不能代表交互时性能。
随后仅请求亮屏，在#7上加载临时时钟模块恢复CPLL800→FRAC246，
不执行熄屏循环、图形重启或刷写。自动熄屏期间#7旧驱动已将bit17清零，
故另外重新应用运行中swap，当前bit17=1、modifier=0、时钟246MHz，守护已停。
**等待用户对下拉控制中心和应用启动的手感反馈**，尚未证明246MHz解决整体慢。
证据：`analysis/performance-20261126-213910-before-246mhz/`、
`analysis/performance-20261126-214050-after-246mhz/`及
`analysis/display-clock-20261126-213958/`。

**显示恢复后性能回归反馈：** 用户报告#7+线性+运行中swap下，
控制中心动画及应用启动均严重变慢。已准备只读CPU/GPU、温度、内存压力、
存储I/O和进程采样工具`tools/capture_performance.py`；
时钟脚本增加`--no-dpms`，可在不熄屏或重启图形会话的情况下对照
CPLL800MHz→FRAC246MHz。**尚未执行采样或调整频率**：
本次SSH超时且COM3打开报I/O995，需恢复连接。
显示清晰不代表性能正常；200MHz是否造成这次整体变慢仍未实测。

**2026-11-26 21:24 用户确认#7运行中最小修复正常：**
用户先确认回退#7后清晰但左右对调，随后仅加载临时data01_swap模块，
将SYS_CTRL bit17从0置1，用户反馈“正常了”。
本轮没有加载clock模块、没有刷boot或重启；只在DRM已息屏时通过会话接口请求亮屏。
确认后的只读频率仍为200MHz，画面却正常，说明此前不能把200MHz单独当作
本次对调/花屏的已证实根因，也不能据此继续强推早期246MHz配置。
当前可用组合为原始r102内核#7 + 线性输出 + 运行中bit17交换；
看门狗inactive、USB configured。**交换模块是临时的，重启持久化、熄屏/亮屏
与USB稳定性仍未验收**。不再安装已撤回的#8。
证据：`analysis/display-swap-20261126-212323/`。

**2026-11-26 21:11 按用户要求已回退原始r102内核#7：**
写入前采集#8现场，并核验完整32MiB旧boot备份。只将mmcblk0p6恢复该备份，
全分区读回SHA256一致；system没有整刷，线性会话配置保留，recovery/userdata未写入。
已重启到#7，新boot_id为`8040bc36-6829-44af-ac30-2e0245f6e9f8`，
DRM观测到modifier=0，USB/SSH正常，明确确认停狗。
根文件系统/boot的内核与两份DTB已同步回r102原版，未加载临时时钟或交换模块。
**等待用户确认这次回退后的实屏清晰度**，没有继续自动加回修复或触发DPMS。
回退证据：`analysis/display-rollback-latest.json`。
`boot-display-fixed`（#8）已标记withdrawn并在安装工具中拒绝再次安装；
其源码和产物保留用于差异分析，不是当前运行版本。

**2026-11-26 20:57 AFBC实屏失败，准备关机后线性模式开机：**
用户确认启用AFBC并重启后更花，出现动态噪点，因此本轮不能通过显示验收。
抓取现场时boot_id为`0fcbfb3a-b50b-4367-b082-661ed5cd9e1b`，
不同于20:38记录，不把这两段当作同一启动现场。
已恢复并校验Phrog/Phosh的线性输出配置，未重启图形界面、未刷分区，
执行sync并安排poweroff，随后SSH已不可连接。
待用户拔线等待约10秒后手动开机，观察内核#8+线性输出；
“关机再开机”仍不等于已经测得所有供电轨完全断电。
证据：`analysis/display-linear-poweroff-latest.json`。
当前不回退boot；仅在本次实屏结果明确后决定下一步。

**2026-11-26 20:38 按用户要求，启用AFBC后整机重启对照：**
只移除两套会话中的线性输出诊断行，并正常reboot一次，没有刷写boot或重启greetd。
新boot_id为`24071b92-7ed4-4eee-8368-4ac7cab8c0fc`，
被动读取确认AFBC modifier、DRM active、bit17=1、像素246MHz、USB configured。
启动后看门狗自动确认停用。**本轮实屏结果仍待用户反馈**；
没有主动发DPMS请求或触发面板断电/重新点亮，保持本轮启动现场。
这不是彻底断电冷启动，也不足以据此证明AFBC或唤醒已稳定。
证据：`analysis/display-afbc-reboot-latest.json`。

**2026-11-26 20:21 AFBC恢复后花屏/黑屏，线性模式已重新启用：**
用户在20:19收尾期间报告花屏，按电源键熄屏后再亮屏为黑屏。
SSH和系统仍在，watchdog inactive；现场DRM inactive，背光bl_power=4，
没有据此推断整机死机。已抓取日志，并只重启图形界面、恢复两套会话的
`WLR_DRM_NO_MODIFIERS=1`。当前亮屏DRM active、modifier=0，
通道交换bit17=1、时钟246MHz。**实屏是否恢复仍待用户确认**。
先保留线性模式，不再恢复AFBC；重装包需整合该限制，旧冻结rootfs尚未包含，
安装器已对该组合暂停写入，避免交付已知会回归的默认路径。
证据：`analysis/display-afbc-regression-latest.json`。

**2026-11-26 20:19 半屏对调已修复并写入boot：** 用户确认运行中开启
VOPB SYS_CTRL bit17后显示恢复（`0x20809808`→`0x20829808`）。
修复已合入内核#8，每次DSI modeset按M10设备树属性设置数据顺序，
并明确分配CPLL 800MHz→FRAC 246MHz时钟。仅boot写入约23MiB，读回哈希一致，
已完成一次新内核启动，boot_id为`9c1e5f09-3065-473a-ad81-bb7a87266a7b`。
启动时无需临时模块便得到正确寄存器和频率，已明确确认停狗。
随后恢复AFBC并重启图形会话，交换位和频率仍正确；/boot内核/DTB已同步并保留旧备份。
**仍待用户确认重启后实屏正常**，不把原先运行中反馈当作新启动的人工验收。
安装对为`final-r102`根文件系统 + `boot-display-fixed`修复boot；
重装命令需加`--boot-override artifacts\boot-display-fixed`，见安装文档。
USB服务已保留并启动，但此前真实失联曾未自动恢复，USB稳定性仍有待处理。
证据：`analysis/display-swap-latest.json`、`analysis/boot-display-update-latest.json`、
`analysis/display-fixed-firstboot-latest.json`、`analysis/display-fixed-finalize.json`。

**2026-11-26 19:57 显示时钟运行中对照：** 用户确认线性扫描仍错位。
发现实际VOP仅200MHz，模式/DSI按246MHz；临时模块切到VPLL整数分频246MHz后，
用户仍确认反向。现已进一步恢复旧正常日志中的CPLL 800MHz → FRAC 246MHz路径，
读回频率正确并重新点亮；实屏结果待反馈，不能称为显示验收通过。
两轮均无整机重启，120秒守护检查后已停狗。boot-only DT候选已生成但未写入，
内核及initramfs与r102完全相同。bit17交换试验尚未执行。

**2026-11-26 19:37 USB恢复与线性扫描对照：** 用户因无法使用错位屏幕输入而重启，
本轮boot_id为`294b0936-7c36-4af1-8484-65200e8fd18b`，COM3和SSH恢复。
已增量部署有限USB恢复服务；一次软件解绑/重绑后新SSH连接成功，启动编号未变，
硬件看门狗仍inactive。物理拔插及真实故障下的自动恢复尚未验收。
只重启greetd，并在Phrog/Phosh启动脚本中设置`WLR_DRM_NO_MODIFIERS=1`；
亮屏DRM状态确认modifier从`0x800000000000051`变为`0x0`。
这只是显示路径对照，**仍待用户确认实屏是否对齐，不能宣称显示已修复**。
修改前脚本已备份；未刷写boot/system/recovery镜像。当前根文件系统有增量文件修改，
冻结的r102镜像未包含这些新改动。详见`DISPLAY-USB-FAULT.zh-CN.md`。

**2026-11-26 18:54 实物显示故障，完整验收撤回：** 用户观察到锁屏画面沿双DSI中线劈裂、
左右半屏交换/错位，触摸按原坐标仍响应。此前仅验证图形进程和启动状态，
不能替代实物显示正确性；eMMC安装/重启实测仍成立，显示验收不通过。
暂不刷system、不恢复Android、不重启或修改显示现场。
面板源码已有`.shutdown = m10_remove`，缺少shutdown不是当前可直接确认的原因。
热重启残留、面板复位、VOP输出/双DSI同步均待现场日志核对，不直接按Gemini推断改线序。
当前Windows仍无平板ACM，USB SSH无有效banner；等待用户插拔Micro-USB恢复连接。
已准备只读抓取工具`tools/capture_display_fault.py`，不触发modeset、复位或块设备写入。
如修复仅涉及内建面板/VOP/DSI及DT，优先只更新boot；模块ABI和配对验证需随实际改动核对。

**2026-11-26 18:45 eMMC安装完成：** `artifacts/final-r102/` 的system/boot已永久写入，
2304MiB system与约23MiB boot逐8MiB传输、逐块精确读回全部一致。
实际 `/dev/mmcblk0p10 / ext4`、图形进程、USB/SSH、音频服务通过；
首次明确确认停狗，并正常重启到第二个不同的内核boot_id，
eMMC测试文件和构建确认记录保留，已知构建健康检查自动停狗通过。
当前系统为eMMC上的postmarketOS；原厂recovery保留，userdata未写入。
证据：`analysis/emmc-firstboot-result.json`、
`artifacts/final-r102/emmc-validation.json`、
`analysis/permanent-transfer-20261126-183131.json`。

验收后Micro-USB ACM/RNDIS再次从Windows消失，后续SSH不可达，
与此前间歇USB问题区分记录，**不声明USB稳定性已修复，也不推断平板关机**。
没有为此再次重启或改镜像；用户回来后检查屏幕、插拔Micro-USB恢复连接即可继续调查。
原厂保留分区在写前已核对，写入仅system/boot；验收后的额外保留分区全量哈希
因USB失联未收集，不把它记成新一次通过。安装/回滚命令见`INSTALL-FINAL.zh-CN.md`。
手机式runtime PM/深睡仍后置且未启用；耳机/麦克风、相机、GPS整合、
电量与无线模块仍非完整适配。r101独立留存在`artifacts/validated-r101/`。

**2026-11-26 18:32 正式安装进行中：** 用户授权转向最终交付与boot/system永久刷写，
停止额外边缘测试及反复恢复recovery。r101守护验证产物已保留在`artifacts/validated-r101/`。
核对发现r101仍固定关闭扬声器功放，因此必要的外放整合另发r102：
上游simple-amplifier匹配模块、已人工确认过的RT5651 mixer路径及DAPM功放控制。
当前Linux中增量验证GPIO0_B3为lo→hi→lo（空闲→静音PCM→空闲）；
音频服务竞争通过临时挂起PulseAudio sink解决测试占用，镜像配置未因此改动。
最终RAM图形/USB/SSH、跨根守护、首次确认、已知构建自动放行、
硬件停喂回原厂recovery均通过。未重复重启整套回归。
最终候选冻结在`artifacts/final-r102/`，清单与实际ext4/initramfs核对通过。
当前已从原厂recovery开始system→boot逐8MiB写入和精确读回；
recovery、uboot、trust、kernel、resource和userdata不写。
**尚未声称eMMC首启成功**，实时进度见`analysis/permanent-transfer-*.json`及device-state。
命令与回滚见`INSTALL-FINAL.zh-CN.md`；深睡仍后置且默认关闭。

**2026-11-26 17:25 系统整合中：** 已生成独立内核、模块、设备树、受保护启动镜像与ext4候选。
用户要求的手机式硬件低功耗已记录为后续独立验收项；候选仅声明电源键唤醒能力，
未开启CONFIG_SUSPEND/CONFIG_CPU_IDLE或盲搬原厂供电休眠规则。
首版守护的错误确认拒绝及45秒超时回原厂recovery已实测；
完整RAM桌面首轮止于测试环境准备，已修正并正在复测新版本。
首次确认绑定构建ID，后续健康启动可自动结束守护的状态逻辑也待本轮验证。
尚未永久写boot/system，r9产物保持原样，安装门槛未放开。
见 `FIRSTBOOT-RECOVERY.zh-CN.md`、`MOBILE-POWER.zh-CN.md`；
当前正在可逆测试，恢复状态以device-state实时记录为准。

**2026-11-26 16:33 阶段结论：** 用户明确本阶段重点为独立 USB-A 可用，
网卡链路稳定性不再继续排查，也不作为系统适配的阻塞条件。
USB-A 已通过 RTL8152B 实物枚举、r8152 绑定、100Mbps 全双工协商；
16:31 复测 DHCP 获得 `<lan-ip>/24`，网关 `<lan-gateway>` 有回复，
Micro-USB 调试同时正常，已证明基本 Host 功能与实际收发。
此轮网关 ping 为 2/3 回复；保留断链记录供以后参考，不扩大本阶段验收范围。
16:32:19 已返回 Android、恢复原厂 recovery，六启动分区校验通过。
当前转回系统整合与 eMMC 首启保护；正式 r9 尚未合入 USB-A 实验。
证据：`analysis/usba-network-result.json`、`artifacts/usba-network/validation.json`。

**2026-11-26 16:25 最新状态：** 独立 USB-A 已用用户接入的 RTL8152B 实物验证。
补齐 `CONFIG_USB_NET_DRIVERS`、`CONFIG_USB_RTL8152` 的独立 native #6 内核，
实测 `0bda:8152` → `r8152` → `eth0`，网线协商 100Mbps 全双工，
Micro-USB ACM/RNDIS 同时保持 configured，看门狗 active。
DHCP 三次 discover 未取得租约；主线日志出现三次 carrier off，不能据此宣称联网可用。
回 Android 后只读调查也发现同一网卡反复 carrier off/on，故尚不能归因主线驱动。
16:24:34 已恢复原厂 recovery 并核对六启动分区，当前 Android；正式 r9 尚未合入 USB-A 实验。
下一步核对网线/对端和 DHCP，随后整合 USB-A 与 eMMC 首启保护；相机继续暂停。
证据：`analysis/usba-network-result.json`、`analysis/usba-network-20261126-162243/`、
`analysis/usba-network-android-readonly.txt`、`analysis/device-state.json`。

**2026-11-26 16:09 最新状态：** 用户明确要适配独立USB-A口；
此前Micro-USB OTG方向理解错误，已纠正。独立USB-A实验复用native #5，
按原厂启用Host0 EHCI/OHCI、PHY0 host及GPIO4_PD1供电，
实机控制器/root hub/供电已正常，Micro-USB ACM/RNDIS保持configured。
当前处于限时RAM诊断，待插U盘/键盘验证物理枚举，临时recovery尚待恢复。
不再要求OTG转换线。实时状态以device-state为准。

**2026-11-26 16:02 最新状态：** 用户已暂停相机，现有实验保留，不作为本阶段验收条件。
本轮已验证停止喂硬件watchdog后实际进入原厂recovery，ADB可用，六启动分区一致；
安装与完整Android回滚的只读预检通过。此为RAM实验，正式镜像完整首启守护仍待集成，
安装脚本已明确要求该保护通过后才允许Linux boot/system写入。
独立USB双角色/XHCI内核已构建并实机通过peripheral首启、ACM/RNDIS、
8MiB RAM传输及正常回Android；Host角色/外设枚举/VBUS未测。
16:01:54原厂recovery恢复，六分区校验一致，当前在Android，未永久写Linux boot/system。
详见`FIRSTBOOT-RECOVERY.zh-CN.md`、`USB-OTG.zh-CN.md`。

**2026-11-26 15:18 最新状态：** 已修正RAM USB监测的心跳读写竞态，
受控停心跳60秒后，平板自主重新绑定一次USB、新认证SSH恢复实测通过。
15:13:56已回Android并恢复原厂recovery、核对六分区；随后开始人工相机验收新轮。
当前在RAM桌面自动登录m10，原厂Gamma后摄预览PID3847已PLAYING且存活，
USB ACM/RNDIS状态正常。此轮临时recovery**仍在使用、恢复待本轮结束**，
约15:28自动回Android，主机恢复程序仍运行。
五档焦点和Gamma画质等待用户人工比较；不宣称USB全部故障已修复。
证据：`analysis/usb-rebind-runtime-result.json`、
`analysis/camera-human-preview-launch.json`、
`analysis/camera-human-session-20261126-151453/session.log`。

**2026-11-26 14:35 最新状态：** m10真实桌面会话下，候选预览已进入PLAYING，
每10秒检查进程、持续两分钟通过；动态曝光66.441ms、原厂Gamma固定控制对照、
静音PCM/MCLK再次通过。14:31:49已自动回Android，原厂recovery恢复、六分区校验一致。
已冻结人工验收包 `artifacts/camera-acceptance/manifest.json`，使用说明
`CAMERA-ACCEPTANCE.zh-CN.md`；14:32只读预检通过。**正式r9未合入这些实验。**
14:34 Android下ADB及Windows平板USB实例又消失，下一轮自动重连故障注入未开始、
没有新写入；实时记录仍为原厂已恢复。曝光修复不等于画质/自动对焦验收通过，
USB根因未确认。醒后需要拔插恢复连接并人工比较画面。

**2026-11-26 14:23 复核：** libcamera候选已实机验证实际曝光66.441ms，
内核曝光3188行、增益约4倍，原厂Gamma固定控制对照通过，静音PCM证明MCLK由声卡自动开关。
13:32与14:12两轮无人值守GUI预览日志复核均发现进程提前退出，
不能记为预览通过；此前“预览进程存活”的文字判断已撤回。
曝光/像素聚合/镜头的无界面结果仍有效。正在RAM副本加入m10自动登录，
再测真正的Wayland预览；正式r9未改。14:18:54已恢复原厂，之后新轮临时recovery已写入，
实时状态以device-state为准。

**2026-11-26 13:55 增量状态：** 两轮带自动回退的 USB 桌面测试通过，
包含一分钟无主动主机流量间隔、RAM传输、后摄六组元数据采样、受限镜头采样、
两分钟预览；USB 未复现故障，根因尚未确认。13:38:27 已恢复 Android、
原厂 recovery，六启动分区一致。2104×1560 将实际曝光上限提高到32.97ms，
15fps仍截在此值；正在独立编译可选 libcamera 动态曝光与原厂Gamma候选。
详见 `USB-ISOLATION.zh-CN.md`、`CAMERA-EXPOSURE-FOCUS.zh-CN.md`。
实时 recovery 仍以 `analysis/device-state.json` 为准。

**2026-11-26 13:05 增量状态：** 原生 #5 的独立 RAM 桌面中，用户已确认外放声音正常，
后摄经 libcamera 预览不再偏绿，但画质/对焦未验收。最新镜头实验 DW9714 已绑定，
四步受限指令 ACK、五档手动焦点常驻程序启动；尚未确认镜头光学效果。
默认/30/15fps 三组元数据表明帧时长改变成功、曝光仍锁在 17.381ms。
约 13:02 USB 失联，暂无法继续实机验证；临时镜头 recovery **仍待恢复**，
见 `analysis/device-state.json`。正式 r9 镜像未合入这些实验。
详细证据和下一步见 `CAMERA-EXPOSURE-FOCUS.zh-CN.md`；
下方 09:25 的“已回 Android/原厂 recovery”只描述当时状态。

更新时间：2026-11-26 09:25（香港时间）。本文件替代早期进度说明；夜间过程见 `NIGHT-RUN.zh-CN.md`。

## 当前状态与交付范围

正式候选为 Linux `7.3.6-m10` #24、设备包 r9、Phosh/Phrog。
r9 已通过完整 RAM ext4、PID 1、OpenRC、图形进程、全新 USB gadget、SSH 和供电模块首启测试。
软件源配置与正式 ext4 一致的最终 RAM 副本已复测通过，安装/回滚只读预检均通过。
原厂 recovery 已恢复，六个启动分区校验一致；当前已正常进入 Android，`sys.boot_completed=1`。
实时物理状态以 `analysis/device-state.json` 为准，不用历史恢复记录推断当前 recovery。

**未永久写入 Android boot/system、userdata 或引导器；eMMC 永久首启尚未执行。**
正式候选与独立相机/无线/GPS 实验分开；实验通过不表示已经包含在正式镜像。

## 已实测的正式系统能力

| 项目 | 结果与范围 |
|---|---|
| 显示 | 双 DSI 1536×2048，终端、图形界面可用；旧 U-Boot 入口和 IOMMU 交接已有局部修复 |
| 触摸 | FT5822 坐标正确，用户确认设置和 Firefox 可操作 |
| Wacom | 坐标、物理分辨率、笔尖和压力正常；拖动/手写应用体验待人工复测 |
| 自动旋转 | 安装矩阵修正后，用户确认横竖屏正常 |
| GPU | Panfrost 渲染器明确为 Mali-T860 MC4，有 GPU 调频；动画卡顿仍未解决 |
| USB | 固定 ACM + Windows RNDIS，172.16.42.1；密码 SSH、正常串口 getty 登录通过 |
| 系统启动 | RAM ext4 → /sbin/init PID 1 → OpenRC 与图形进程通过，不是仅 chroot |
| 服务 | r9 polkit、ModemManager、蓝牙守护进程正常启动；蓝牙服务启动不证明存在无线芯片 |
| 外部供电 | 只读 RK818 模块自动加载，USB ONLINE=1，UPower on-battery=no；插拔测试未做 |
| 电量 | 读取 BQ27542 原始 SOC；Android 同一时刻 BQ=80%、UI=100%，未改校准或强制百分比 |
| 音频 | 声卡、mixer 和两秒 48kHz 双声道数字静音 PCM 传输通过；扬声器功放保持关闭，未听音 |
| 恢复 | Linux 正常返回 Android；可在 RAM Linux 恢复原厂 recovery 并完整读回；随后进入原厂 recovery ADB 通过 |
| 看门狗 | 硬件超时、正常截止时间、动态截止时间、停用/重新启用通过；不声称覆盖所有休眠/总线故障 |

账户 `m10`，测试密码 `<redacted-password>`。正式安装后应修改。
诊断镜像自动启用 30 分钟测试截止时间，独立硬件超时约 21 秒；风险测试使用更短截止时间。
正式启动镜像不安装免密 root 串口，也不默认开启会到期重启的诊断守护进程。

## 相机：底层已通，仍为独立实验

Android HAL 和板级配置确认后摄 IMX258、前摄 GC2375。
恢复了电源/复位/待机脚、24MHz 时钟和 I2C 地址：后摄 `1-0010`，前摄 `1-0037`。
后摄使用现有主线 IMX258 驱动；前摄使用基于 Rockchip GPL 参考序列的本地固定模式实验驱动。

前后摄分别在独立设备树配置下，通过 CSI/rkisp1 连续完成 **8 帧 640×480 YUYV、每帧 614400 字节**的缓冲出队。
测试数据全部丢弃到 `/dev/null`，未保存照片或视频。
这仅证明基本采集链路，尚未验证画质、3A、对焦、双摄动态切换或桌面相机应用。
共享电源和 CSI 的双摄整合不能只把两个实验节点同时启用。

证据：`analysis/rear-camera-stream-result.json`、`analysis/front-camera-stream-result.json`。
实验源码与构建脚本保留，实验镜像在 `artifacts/camera-experiment/`；不属于正式 boot/system 镜像对。

## GPS：主线接收与 gpsd 已验证，尚未定位

原厂虽然设置 `ro.factory.hasGPS=false`，但这台实机持续输出有效 NMEA。
原厂 HAL 配置指向 TD1030，使用 UART3 `/dev/ttyS3`、9600 8N1，GPIO4_D5 高电平常供电。
独立主线设备树实验连续 15 秒收到 89 条校验正确报文，0 条坏帧；
gpsd 也识别为 NMEA0183，客户端转发 84 条正确报文并返回未定位 TPV 状态。

本轮可见卫星和使用卫星均为 0，没有定位成功；
下一步需人工将平板放到开阔位置验证搜星、天线和首次定位，再整合应用定位接口与省电策略。
测试没有向 GPS 发送配置命令。正式 r9 未包含 GPS 实验配置。
详情见 `GPS-EXPERIMENT.zh-CN.md`，结果见 `analysis/gps-mainline-result.json`、
`analysis/gpsd-mainline-result.json`。

## 无线与性能调查结论

无线实验已补齐 RK818 32kHz 时钟、GPIO 和 UART serdev 支持。
SDIO 控制器实际探测后无卡；蓝牙驱动绑定、低功耗时钟开启、原厂使能脚拉高后仍无有效硬件身份。
`hci0` 可由驱动创建，不能当作模块实装证据。尚无法区分缺硬件、供电断开或实际接线不同。
未盲装固件/校准文件，正式设备树不启用这些实验无线节点。

主线时钟框架样本显示 DDR 为 856MHz；这不是实际带宽测试，也不能据 DMC 节点缺失就断定锁低频。
2K 离屏 shader 对照约为 schedutil 17.0ms、CPU performance 16.5ms，随后恢复原策略。
该测试不是 GTK 翻页 FPS；未设置全局高频或全局 GTK 渲染器覆盖。

## 主要待办

- 用户独立执行永久安装后，验证 eMMC 首启、缓存和内存表现；当前 RAM 成功不等于已安装。
- 相机画质/3A/对焦、双摄切换、libcamera/应用整合。
- GPS 开阔环境搜星、天线/首次定位验证，以及正式包中的定位服务和按需供电整合。
- 无线模块实装与实际电源/接线确认。
- USB Host/OTG 角色切换、外设供电和插拔验证；用户确认本机没有 TF 卡槽，不安排 TF 适配。
- 电量算法、充电策略、插拔、温度限制；不以改写校准掩盖差异。
- 实际听音、笔拖动/手写、正常关机、休眠/唤醒与 GTK 动画测量。
- 通用发行版 initramfs 的 ext4 接管早期调试仍未解决；正式包使用已验证共用交接代码的 M10 专用 initramfs。

## 文件与刷写

- `artifacts/full/android-postmarketos-device.img` → boot。
- `artifacts/full/pmos-eben-m10-rootfs.img` → system；原始 ext4，放得进原厂 3GiB system。
- `artifacts/full/install-manifest.json`、`SHA256SUMS`：已生成，绑定本轮最终镜像与实测结果。
- `analysis/device-ext4-boot-result.json`：精确 kernel/DTB/交接脚本/USB 服务绑定的 RAM 证据。
- `analysis/r9-runtime-result.json`：服务、供电、串口及静音 PCM 证据。
- `analysis/final-install-preflight.json`、`analysis/final-delivery.json`：最终预检与交付记录，以最新生成结果为准。
- `artifacts/validated-r7/`、`artifacts/validated-r8/`：冻结的历史可用基线。
- `live/20261125-173832/` 和工作目录的 `system.img`：已核对的原厂备份。

具体安装、试跑、恢复命令见 `刷写与恢复.zh-CN.md`。
关机时按住音量上、下并插 USB 可进入 Rockchip download；没有依赖 fastboot。
不要把裸 Image 写进原厂 kernel 分区，也不要用早期未对齐镜像。
