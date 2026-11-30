# r102 显示与 USB 故障调查

2026-11-26 19:25。本文件记录未验收的修复工作，不代表已解决。

## 已保存的现场

`analysis/display-fault-20261126-191052/` 包含完整dmesg、DRM、时钟、GPIO、
USB、进程、亮屏后的压缩扫描输出状态及合成器截图。
这次boot_id不同于18:42的第二次启动，故不能当作同一热重启现场。
用户报告的左右交换、拼接错位仍未经过实物复核。

截图 `compositor-before.png` 本身排布正常；亮屏DRM扫描缓冲modifier为
`0x800000000000051`，逻辑尺寸1536×2048，DSI模式246MHz/60Hz。
这支持进一步区分合成结果与扫描输出，但不足以单独确定双DSI或AFBC哪一项有错。
面板源码已有shutdown回调，不能声称是缺少shutdown导致。

截图工具仅临时放在平板/tmp，未安装新系统包。
通过桌面DisplayConfig的PowerSaveMode请求亮屏以抓现场，不修改内核寄存器。
尚未禁用modifiers、重启图形、修改boot或写入system镜像。

## USB现象与待测试措施

19:10 COM3与SSH均成功，随后COM3仍可列出、RNDIS网卡为Up且地址172.16.42.2，
但SSH失败，串口打开报Windows I/O 995。Windows新socket曾选择TUN地址198.18.0.1，
直接绑定172.16.42.2也超时，邻居地址未解析，因此不能只归因TUN。
为平板地址创建ActiveStore临时直连路由尝试被Windows拒绝访问，未改成任何路由。

已准备 `pmos/device-eben-m10/m10-usb-recover`、`m10-usb-link-watch` 及OpenRC服务：
仅操作现有g1 gadget绑定，不改变角色、不重启系统；
未配置且有数据线供电时有限重试；有效suspended不视为故障；
有明确且限时的调试心跳时，可额外覆盖configured但数据通道卡住的场景。
这些代码尚未部署/验证，不作为USB已修复的依据。

恢复调试后先部署可回滚的USB恢复逻辑，再短暂重启图形会话对照
WLR_DRM_NO_MODIFIERS=1，并用实际DRM扫描缓冲与用户观察共同验收。
system/recovery不整刷；如证据要求内核修复，再准备ABI匹配、仅boot的候选。

## 19:28 后续连接检查

用户已将亮屏超时延长到12分钟。本次Windows枚举中既无0525:a4a2、
COM3，也无平板RNDIS网卡；172.16.42.2本地地址已不存在，ADB列表为空。
因此目前无法通过SSH或串口部署修复，不能声称自动重连措施已生效。
上述恢复脚本、监测脚本及两个OpenRC脚本已通过WSL `/bin/sh -n`语法检查，
但尚未在平板上执行，连接恢复和重连行为仍待实测。

需要用户在仍运行的Linux桌面打开终端执行
`sudo rc-service m10-usb restart`，保持Micro-USB连接。
这调用当前已安装服务重新绑定USB gadget，不要求进入recovery或刷写镜像。
如果报错，应保留原始输出；不能把未知错误当作服务已恢复。

## 19:37 已部署与实测

用户说明错位屏幕无法输入命令，已自行重启。本轮boot_id：
`294b0936-7c36-4af1-8484-65200e8fd18b`。COM3与SSH均恢复。
不再要求用户在不可用的屏幕上输入恢复指令。

USB恢复脚本和服务已安装，加入default runlevel，且服务已运行。
部署清单与备份位置见`analysis/usb-recovery-deployment.json`。
主机仅在本次14分钟调试窗口内发送心跳，超时后不继续启用心跳故障判断；
普通有数据线但未配置的状态仍采用有限重试，suspended本身不作为故障。
一次通过nohup异步执行的USB解绑/重绑测试通过：
新SSH连接可用、UDC configured、USB地址恢复、boot_id未变、看门狗inactive。
证据：`analysis/usb-rebind-20261126-193542.json`。
这验证软件重绑操作，不等同于物理拔插或真实死锁下的自动恢复。

显示对照仅修改两个会话启动脚本，在shebang之后加入
`export WLR_DRM_NO_MODIFIERS=1`，然后重启greetd。
`analysis/display-linear-20261126-193453/after-active.txt`
确认亮屏扫描缓冲modifier为`0x0`，对应原来的`0x800000000000051`。
Phoc环境也确认设置生效。实屏是否恢复仍待用户反馈，不据此认定AFBC是根因。
最初采集因可选的`/var/log/messages`不存在而返回非零；
图形重启实际已完成，后续已重新保存有效的亮屏DRM证据，没有重复应用修改。

回滚显示对照时，在SSH root shell执行：

```sh
cp -p /var/lib/m10-debug-backup/display-linear-20261126-193453/phrog-greetd-session /usr/libexec/phrog-greetd-session
cp -p /var/lib/m10-debug-backup/display-linear-20261126-193453/phosh-session /usr/bin/phosh-session
rc-service greetd restart
```

如需停用新USB监测服务，执行`rc-service m10-usb-link-watch stop`及
`rc-update del m10-usb-link-watch default`。
未重新整刷任何分区，boot/recovery未写入；system上的根文件系统已增量安装
恢复脚本、服务和上述会话脚本。冻结的r102产物不包含这些增量修改。

## 19:57 时钟异常与两次运行中对照

用户确认关闭AFBC后仍错位，所以该对照未解决故障。
亮屏实际`dclk_vop0=200000000`，而DRM模式clock为246000 kHz；
两路DSI每路VID_PKT_SIZE为768，VOP双通道使能，data01_swap(bit17)为0。
完整只读寄存器证据为`analysis/display-registers-20261126-194558.txt`。

已编译与当前7.3.6-m10内核匹配的临时模块`kernel/debug/m10-display-clock.c`，
仅针对M10显示时钟，支持卸载恢复原像素时钟路径。
第一次切到VPLL 984MHz、DIV 246MHz，执行DPMS关闭/点亮，读回确认246MHz；
用户随后明确反馈仍反向，故不能把时钟修正当作完整显示修复。

按用户提供的旧实测记录`live/overnight-linux-20261126-011102/clocks.txt`
293–295行，再切回同一条CPLL 800MHz → DIV 800MHz → FRAC 246MHz → VOP路径。
运行中读回三项频率一致，重新点亮成功，用户对这次对照的实屏反馈尚待收集。
两轮均临时启动120秒首启守护，并在检查后用confirm-existing确认停狗，
watchdog为inactive，boot_id仍为`294b0936-7c36-4af1-8484-65200e8fd18b`。
证据目录由`analysis/display-clock-latest.json`索引；每轮保存before/after/guard-stop。
这些时钟改动**无需整机重启即可生效**，但仍是临时模块，重启会丢失。

设备树源已加入CPLL/DIV/FRAC的明确分配，候选只更新DTB并复用r102原样的
内核、守护initramfs、头部命令行及资源填充。产物位于
`artifacts/boot-display-clock/`，SHA与配对信息见manifest.json。
已通过DT编译、属性读回、Android镜像打包/解包校验，**尚未写入或启动测试**。
不以该候选替代r102冻结产物，也未因时钟对照失败而重复刷写。

已查阅的瑞芯微develop-4.4显示驱动仅作为厂商参考，不等同于本机原厂源码；
bit17的交换对照尚未执行，不能声称其应当设成1。

## 20:19 运行中显示恢复、boot固化与重启实测

用户确认恢复CPLL分数分频后仍然反向，因此仅修时钟不能解决半屏对调。
随后在显示active时运行`m10-display-swap`临时模块，保留其它位，只设置
SYS_CTRL bit17并提交CFG_DONE。首次立即读回太早，模块已还原并退出；
增加50ms等待跨帧锁存后，读回从`0x20809808`变为`0x20829808`。
用户在该操作后明确反馈“现在正常了！”，已记录为运行中实屏确认。
不能把之前的I/O错误误解成硬件不支持bit17；后续稳定读回和实屏均支持其生效。
证据：`analysis/display-swap-20261126-201026/`。

持久修复为`kernel/m10-vop-data-swap.patch`及DTS中的
`eben,dsi-data01-swap`，由`scripts/prepare/prepare_display_swap.py`可重复应用。
仅M10显式声明该属性；驱动在每次DSI modeset更新bit17和内部寄存器缓存，
避免裸写在后续图形重启、熄屏/亮屏时被驱动旧缓存覆盖。
同时明确CPLL/DIV/FRAC时钟链，修复另行确认过的200MHz错误初始状态。

`artifacts/boot-display-fixed/`保存内核#8、DTB、修复boot和manifest。
内核配置与r102逐字节一致，首启initramfs也逐字节保留，配对相同rootfs构建ID。
写入前保存完整32MiB旧boot副本到
`analysis/boot-display-update-20261126-201420/boot-before-display.img`
（具体路径以`analysis/boot-display-update-latest.json`为准）。
只写mmcblk0p6，并在重启前读回23MiB镜像哈希一致；
没有重新整刷system或写入recovery。

20:15实际启动新内核#8，boot_id
`9c1e5f09-3065-473a-ad81-bb7a87266a7b`与上轮不同。
没有加载临时clock/swap模块，启动即bit17=1、像素246MHz、DIV800MHz；
USB configured，声卡及simple-amplifier模块存在。
更新前暂存旧确认记录，要求本轮显式确认；运行检查后确认停狗，
watchdog inactive。`analysis/display-fixed-firstboot-latest.json`索引全部证据。

已同步/boot中的内核和两份DTB，旧文件保存在
`/var/lib/m10-debug-backup/boot-display-finalize`。
撤回无效的WLR_DRM_NO_MODIFIERS诊断修改，AFBC重新生效；
图形重启后寄存器和时钟保持正确，看门狗仍inactive。
第一次复核时桌面DBus服务尚未就绪，后续读回已成功，
脚本已加入有界等待，不再把服务启动中的瞬时错误当作最终失败。
证据：`analysis/display-fixed-finalize.json`与候选目录runtime-finalize文件。
**重启和恢复AFBC后的实际屏幕仍待用户最终确认**。

USB方面，20:05附近再次失联，之后COM3和SSH恢复；
当前证据不足以确认是监测服务自愈还是用户/主机侧动作，
不能声称新服务已解决真实失联。旧内核日志保留DWC3
`end transfer failed: -110`及`failed to clear STALL on ep2in`等线索。
当前USB恢复服务仍在，但USB稳定性是独立后续任务。

## 20:21 AFBC回归与远程恢复

用户在恢复AFBC后反馈花屏，电源键熄屏/亮屏后变为黑屏。
现场boot_id仍为`9c1e5f09-3065-473a-ad81-bb7a87266a7b`，
SSH可用、watchdog inactive、USB configured，DRM inactive，背光bl_power=4。
没有观察到内核崩溃证据，不能直接称为睡死；本轮内核仍禁用系统挂起。
现场完整尾部日志与DRM状态保存在
`analysis/display-afbc-regression-20261126-202035/scene.txt`。

未再重启整机或刷写，已重新给Phrog/Phosh会话加回
`WLR_DRM_NO_MODIFIERS=1`，重启greetd并通过会话接口请求亮屏。
亮屏读回modifier=0、active=1、bit17=1、像素246MHz，看门狗仍inactive；
用户对实屏恢复的反馈尚待收集。该对照只支持先保留线性输出，
不足以把花屏/黑屏的具体根因直接确定为某个AFBC硬件缺陷。
半屏交换修复仍由内核负责，不能把本次回归误记为此前交换位设置无效。

修复boot的manifest已标记`requires_rootfs_linear_scanout=true`。
当前会话修改会保留在已安装的根文件系统中；冻结r102镜像没有该修改。
安装工具对需要此项而尚未整合的组合拒绝完整重装，Android恢复不受影响。
下一步先确认实屏恢复与线性模式熄屏/亮屏，再决定如何整合到交付产物。

## 20:38 AFBC启用后一次整机重启

用户的直接建议是启用压缩后重启，其引用建议则保留线性模式；
本轮遵循用户自己的直接要求，移除两套会话的诊断行，然后正常reboot一次。
没有重新刷分区，也没有先重启图形服务或执行DPMS熄屏/亮屏。
修改前脚本在`/var/lib/m10-debug-backup/afbc-reboot-20261126-203741/`，
对应工具为`tools/test_display_afbc_reboot.py`。

新boot_id为`24071b92-7ed4-4eee-8368-4ac7cab8c0fc`。
被动抓取确认AFBC modifier=0x800000000000051、DRM active、SYS_CTRL=0x20829808，
像素时钟246MHz、USB configured。早期抓取时首启狗仍active，
29秒时再次核对已inactive，已知构建启动确认服务started。
**实屏显示正常与否仍待用户确认**，不把软件扫描正常当作物理验收。
全过程没有发DPMS请求；reboot不是整机断电冷启动。
即便用户确认本轮画面正常，也仍需独立验证面板断电/恢复，
不能因此直接断言AFBC无问题或热恢复就是唯一根因。
证据索引：`analysis/display-afbc-reboot-latest.json`。

## 20:57 AFBC重启仍失败，线性输出加关机/手动开机对照

用户报告更严重的动态花屏，AFBC重新启动对照的实屏验收失败。
本次读到boot_id为`0fcbfb3a-b50b-4367-b082-661ed5cd9e1b`，
与20:38的`24071b92-7ed4-4eee-8368-4ac7cab8c0fc`不同；
中间启动原因未确认，不能将后续现场归为20:38同一启动。

`tools/prepare_linear_poweroff.py`已保存该现场、备份两份会话脚本，
加入并哈希校验`WLR_DRM_NO_MODIFIERS=1`，执行sync后安排正常poweroff。
没有重启greetd、没有普通reboot、没有写boot或重新整刷system。
会话配置写入当前rootfs，下一次启动生效。
关机请求之后新的SSH连接不可用，但单凭这一点不能证明全部电源轨关闭；
也不能将当时Windows仍短暂列出COM3解读为关机失败或完全掉电。

需用户等关机后拔掉Micro-USB，等待约10秒，再手动开机，
先观察画面，再接回电脑抓取证据。当前未执行boot回退；
只有内核#8+线性输出在这次启动仍异常时，再决定是否回退到完整旧boot备份。
若后续回退到#7，已有的bit17运行中修复也会丢失，不能把旧boot当作全功能正常交付。
证据：`analysis/display-linear-poweroff-latest.json`及其目录before/config/poweroff文件。

## 21:11 回退到19点使用的原始r102内核#7

用户要求回退至19点的版本。首次COM3虽枚举但串口配置失败，SSH也超时；
完整旧boot备份在本地已核验，连接恢复后才执行任何写入。
采集前现场boot_id为`d77cf838-6b80-4a21-ae73-97c07ee328b0`，
不能把它当作先前#8任一启动；该场景另存before-scene.txt。

`tools/rollback_display_boot.py --write`已：

- 验证boot分区为mmcblk0p6、起点122880、65536扇区及当前#8镜像哈希。
- 核验旧boot完整32MiB哈希为
  `1d2e74e9e3e7d5fe0ef2163f81cd7a1d74b71da1f1b8642f9e0706b781afab0c`，
  其中有效Android镜像与冻结r102逐字节对应。
- 保存当前#8完整boot到本轮证据目录，恢复旧boot后核对全分区哈希一致。
- 保留两套会话的线性输出设置，暂存确认记录，只请求一次正常重启。

`tools/verify_display_rollback.py`随后验证新boot_id
`8040bc36-6829-44af-ac30-2e0245f6e9f8`且uname为#7，
抓取DRM modifier=0、时钟树和dmesg，USB/图形进程/根设备通过，
同步/boot内核及两份DTB回r102原版，显式确认停狗。
没有加载时钟或data01_swap临时模块，没有请求DPMS或重启图形会话。
**尚待用户确认回退后画面是否清晰**；如果左右仍反，应先记录，
不能在该人工反馈前直接恢复20:10的两个运行中设置。

证据：`analysis/display-rollback-20261126-211020/`，
索引`analysis/display-rollback-latest.json`。
没有重新整刷system或写入recovery/userdata；根文件系统的/boot文件同步属于增量修改。
失败的#8候选已标记withdrawn，两个安装入口都拒绝再次安装该产物，
本地源代码与补丁暂保留供下一阶段拆分实验使用。

## 21:24 #7上仅交换bit17，用户确认正常

用户确认回退后的画面清晰但左右对调。SSH当时再次超时，
但COM3可正常交互；通过串口登录及sudo，仅安排已有USB恢复脚本解绑/重绑，
新SSH恢复，期间boot_id未变。认证提示实际为sudo包装的
`[sudo: ...] Password:`，首次自动匹配未完成；随后完成认证并执行USB恢复。
没有因为SSH故障再重启设备。

首次`--no-wake`交换测试发现DRM未active而在检查处停止，未启用看门狗或写显示位。
随后标准会话接口请求亮屏，再仅加载bit17交换模块，
读回SYS_CTRL从0x20809808变为0x20829808；短期守护确认停用。
用户随即明确反馈“正常了”。
证据：`analysis/display-swap-20261126-212323/`；
`human-confirmed-runtime.txt`记录用户确认后的运行状态。

关键反证：确认后像素时钟实际仍为200MHz，未加载任何clock模块，
显示却清晰且顺序正确。因此246MHz不是本次半屏对调修复的必要条件，
此前关于时钟异常能解释本次故障的推断尚未证实。
本轮有效最小组合为原始#7、线性输出、运行中bit17交换。
不据此断言#8的哪一项早期改动是花屏根因，仍需后续独立拆分。
目前不重启、不熄屏、不刷写，保持用户确认的可用状态；
临时交换在重启后会丢失，之后modeset也可能受驱动缓存影响，
持久化与显示掉电恢复仍是独立未完成项。

## 21:41 性能退化后的246MHz对照

用户反馈控制中心及应用启动均明显变慢。起初SSH和串口均不可用，
用户指出COM3存在后再次测试发现串口已能正常登录，但SSH仍超时。
修正`serial_usb_recover.py`对系统sudo提示`[sudo: ...] Password:`的匹配，
通过串口安排USB-only重绑，SSH恢复；没有重启平板或改代理。

先抓取`performance-20261126-213910-before-246mhz`：
root确为eMMC ext4，约2.7GiB可用，swap为0、温度约30°C、
未见采样窗口的内存回收或I/O阻塞。采样时DRM已自动inactive，
故仅为空闲基线，不能据此排除交互时GPU、CPU调频或带宽瓶颈。
GPU存在devfreq升频历史，单次200MHz空闲值不等于被锁频。

只请求一次会话亮屏后，`test_display_clock_live.py --fractional --no-dpms`
运行中恢复CPLL800MHz→DIV800MHz→FRAC246MHz→VOP，读回一致，
不做熄屏循环、不重启greetd、不刷boot，守护确认停用。
亮屏时bit17已被旧驱动缓存恢复为0，因此卸载并重载临时swap模块，
以`--no-wake`重新设置bit17=1，无额外显示供电变化。
这一观察确认目前临时swap也可能在重新modeset后失效，不只是重启后丢失。

后续只读采样保存在`performance-20261126-214050-after-246mhz`：
DRM active、线性modifier、246MHz确认，仍无swap使用。
CPU/governor/GPU频率未作额外调整。用户尚未给出这一状态的性能反馈，
不能称为性能修复通过。也不能把当前246MHz等同于已经固化的可安装版本。

## 21:54 按用户要求持久化并重启一次

用户反馈运行中再次清晰但仍卡，要求参数持久化后重启。
未重新构建或刷入boot，仍保持原始r102 #7。
`m10-display-late`安装到default runlevel，等待图形active，
然后按运行中成功顺序恢复246MHz，并加载`m10-display-swap-cached`。

此前反复左右对调的寄存器已确认为bit17被恢复到0。
新模块从实机BTF核对#7的VOP结构布局，同时更新regsbak与硬件，使用原驱动的
vop_lock和reg_lock保护；不再依靠不断裸写MMIO。
模块严格匹配完整#7版本和M10设备，还检查显示active及1536×2048。
它访问私有驱动结构，是该精确旧内核的兼容处理，不能作为通用ABI支持。
装载前后的cache、硬件值记录在dmesg，卸载可恢复原位。

当前会话调用服务时因桌面自动熄屏而等待。只请求亮屏后服务成功应用，
硬件与cache均从0x20809808改为0x20829808，守护确认停用。
随后正常reboot一次；没有重新刷分区、没有再重启图形或触发DPMS循环。
新boot_id为`e922e831-5f18-4def-a123-5c0fa97951ad`。
被动读取验证#7、两个模块自动加载、服务started、时钟246MHz、
DIV800MHz、FRAC246MHz、线性modifier、硬件bit17=1、看门狗inactive。
早期验证会在服务尚未完成时重试，最终以全部检查通过为准。

这验证的是启动参数持久化，不是用户已经确认速度恢复，
也不表示面板真正掉电/重新点亮已经通过。
用户本轮重启后显示和性能反馈待收集。
证据：`analysis/display-late-reboot-20261126-215325/`，
部署索引`analysis/display-late-deploy-latest.json`。

## 22:10 性能恢复后，高亮边缘闪烁

用户明确确认响应速度恢复；随后发现边缘闪烁与高亮有关，
降低亮度时不明显，误调到0后已自行恢复。
当前#7启动编号未变，自动服务仍正常，246MHz、bit17=1和线性输出保持，
不能将该闪烁误写为半屏对调复发。

只读采样满亮11/11时，PWM驱动报告请求25000/25000ns、
实际24998/24998ns，持续5次读回稳定。这是软件报告，不是示波器实测。
准备降一档前用户已自行改到3/11，工具检测后跳过写入，
真实低亮记录为请求2500/25000ns、实际2486/24998ns。
原厂和主线DT的周期均25000ns。满亮100%报告不支持简单地把现象归因
“低频PWM调光”，但不能据此排除电源噪声、背光驱动或面板内部调制。
自动环境亮度ambient-enabled=false，idle-dim=true；不擅自改动这些设置。
电量计电流等样本仅供关联，不是背光电源轨测量，不能作为供电故障的确认。

下一步使用`test_brightness_step.py`固定到非零亮度做视觉对照，
平板本地120秒后若仍为试验值则恢复原非零亮度，
即使SSH再断也不依赖主机执行恢复。
不改变PWM周期、显示时钟、压缩或DSI供电。
面板初始化的0x55=2设置可作为后续排查方向，当前尚未修改，
也没有证明它引起本次闪烁。

## 22:52 用户要求的200MHz内核持久版本

先前运行中从246MHz撤回200MHz，读回200MHz且bit17仍1；
随后USB断开，守护确认返回ConnectionResetError，未确认停狗。
后续发现设备在原厂recovery，不能把该过程中未收集的实屏当作对照通过，
也没有证据区分是守护回退还是用户侧启动操作。

用户要求持久内核后重启，故生成独立`boot-k7-swap-only`候选：
直接复制冻结r102 DTB，仅用fdtput增加VOP `eben,dsi-data01-swap`。
排序反编译结果去掉这行后与基线完全相同；
原有VOP总线assigned-clocks保留，没有新增像素父时钟或分频分配。
内核复用已有通道修复二进制，配置与r102一致，守护initramfs原样保留。
uname仍为#8，只是内核二进制编号，并非此前#8+早期246MHz的失败组合。
候选manifest记录了复用关系，不宣称重新得到一个#9。

原厂recovery通过by-name核对boot在p7、system在p11，
物理起点分别122880/811008，与主线p6/p10同一物理分区。
原始boot哈希正确。多行ADB命令最初未取得完整执行标记，
改为传脚本后发现旧adbd不可靠传播退出状态；
脚本增加EXIT状态标记，明确定位到原厂4.4内核拒绝rw挂载当前ext4，
返回Invalid argument。ro,noload身份读取成功，未强制移除文件系统特性。
recovery阶段没有写入boot，/boot仍核验为原始r102；没有移除服务或确认文件。

随后正常启动已有#7，在Linux中用其原生ext4读写支持完成增量修改：
备份/boot和服务链接、停用m10-display-late、只写新boot并读回哈希、
同步/boot内核DTB、暂存确认记录，正常reboot一次。
recovery/system/userdata均没有整刷，system只有这些文件级增量改动。

首次验证脚本错误地要求VOP没有assigned-clocks；
基线本来有400/100MHz总线时钟，已修正为检查没有新增assigned-clock-parents。
该检查失败不表示设备树真的添加了像素时钟。期间USB间歇失联，未先确认守护。
连接恢复后，22:52全部运行检查通过并明确确认停狗：
boot_id=`64424f6c-9daf-44be-9131-aae70c2cf653`、
实际像素200MHz、bit17=1、modifier=0、图形active，
无m10_display_clock/swap/swap_cached模块，无晚启动显示服务。
DRM名义模式仍246000kHz，不把它误写成实际像素时钟；
这是保持原始#7时钟行为的对照版本，不宣称面板时序已完整校准。

当前亮度3/11，没有为结束测试自动提亮。
**尚待用户确认画面清晰、左右正确、较高亮度闪烁及响应速度**。
候选和准确写入记录见`artifacts/boot-k7-swap-only/manifest.json`、
`analysis/swap-only-install-latest.json`和
`analysis/swap-only-firstboot-latest.json`。
旧r102完整boot备份仍可回滚，本轮没有再次覆盖recovery。

## 23:04 VPLL整数246MHz对照和原厂DCS核对

用户认为持久200MHz版本差别不大，要求对照VPLL984MHz/4，
并核对面板0x55等原厂参数。
操作前boot_id为`9f11ad64-09b0-4679-8086-c194adb4d069`，
实际200MHz、无临时显示模块、亮度3/11、DRM已idle。
本轮没有刷写候选或更换内核。

`tools/test_vpll_integer_live.py`只在已有idle状态时请求会话亮屏，
随后安排平板本地nohup脚本：启动短期硬件守护，加载时钟模块整数路径，
保存时钟/寄存器证据，并在EXIT处理里本地confirm-existing与验证inactive。
USB即使断开，正常完成的本地脚本仍会停狗；真正内核冻结仍由硬件期限兜底。
本轮已读到事务退出0和M10_GUARD_INACTIVE。

结果为VPLL984MHz、pixel DIV246MHz、pixel父节点DIV而非FRAC、
SYS_CTRL=0x20829808。DSI时序寄存器未重配，未改变CABC或背光值。
不能把“未选分数支路”直接写成实测零时钟抖动，也未测量面板真实帧率。
像素时钟与模式总量的理论值接近60Hz，并非对面板输出作示波器认证。
这是临时运行中对照；现有boot的默认仍是原来的时钟路径。

原厂hardware.json初始化序列解码：
11延时120ms、51ff、5502、532c、29延时120ms。
退出序列为5300、28延时120ms、10延时152ms。
当前panel-eben-m10.c的对应DCS负载一致，
故没有证据表明0x55=2是移植抄错，但一致不证明它在当前工作条件下无影响。
当前不同时修改CABC，先取得VPLL高亮实屏反馈。
证据：`analysis/vpll-integer-latest.json`指向本轮transaction.log，
以及`analysis/panel-stock-dcs-comparison.json`。

## VPLL实屏失败后撤回，重建历史基线

用户明确反馈VPLL整数246MHz后更闪，低亮也明显，
因此本次路径不能作为已通过配置或固化进boot。
`analysis/vpll-integer-latest.json`已记为physical_test_failed、withdrawn。

平板本地nohup脚本开启短期守护后卸载clock模块，
读回200MHz并在EXIT中confirm-existing，最后验证watchdog inactive。
未触发重启或DPMS，内建bit17及现有boot保留，CABC没有改动。
当时亮度3，无试验恢复锁，因此没有覆盖用户的亮度设置；
随后只读亮度6也保持原样。恢复200后是否仍闪，需要用户确认。
原始事务和后续只读快照见`analysis/vpll-withdraw-latest.json`索引。

对照历史正常RAM的01:11及02:07 clocks.txt，实际也是
CPLL800MHz→分数246MHz→VOP，并非未使用分数分频。
不能据VPLL失败就断言一定是某个PLL的硬件缺陷；
运行中切源和从开机建立同频率也不是同一条件。
同样，DCS与原厂一致不是排除面板内部调制或供电的证据。
本轮不继续叠加CABC/背光/内核改动，先保留已撤回的状态，
后续以正常RAM和20:10运行中正常记录为基线拆分差异。
比较表见`analysis/flicker-baseline-comparison.json`。
服务代码、备份、停用和内核版本限制见`DISPLAY-LATE-K7.zh-CN.md`。
