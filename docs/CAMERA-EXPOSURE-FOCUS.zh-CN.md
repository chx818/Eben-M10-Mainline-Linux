# 后摄曝光与对焦：建议核对和下一轮实验

**2026-11-26 15:30 用户决定暂停相机工作，现有画质/光学对焦未验收。**
保留候选和工具供以后继续；暂停期间不再启动相机实验。
最后人工验收轮已自动结束，15:29:16原厂recovery恢复并校验六启动分区。
本阶段转向基础系统与首启恢复准备。

## 2026-11-26 14:35 最终复测与交付

`analysis/usb-camera-20261126-142515/` 是本轮最新成功证据：
RAM副本自动登录m10、UID10000、tty7活动会话、wayland-0存在；
候选预览明确使用`/opt/m10-libcamera-exposure/profiles/stock-gamma/rkisp1/imx258.yaml`，
动态VBLANK与原厂LOG Gamma日志均确认启用，进入PLAYING；
每10秒检查一次指定PID，持续两分钟，最后正常终止。不是人工观感验收。

复测曝光：30fps为33116µs、增益约7.88–8.0；
15fps为66441µs、增益约3.94–4.03。传感器控制读回与元数据一致。
固定曝光Gamma对照再次得到p1/p50/p99：
普通43/78/145、原厂24/58/150。
静音PCM/MCLK再次通过，前/中/后使能计数0/1/0。

14:31:49自动返回Android，恢复原厂recovery并核对六启动分区。
14:32:41人工验收入口只读预检通过；可复现入口、冻结哈希与证据：

- `tools/start_camera_acceptance.py`
- `artifacts/camera-acceptance/manifest.json`
- `analysis/camera-candidate-runtime-result.json`
- `CAMERA-ACCEPTANCE.zh-CN.md`

正式r9未合并。原厂黑电平/电量计/校准参数未改；
前摄、双摄切换、拍照保存、自动对焦、人工画质仍未验收。
另准备了原厂AWB增益曲线，仅是未通过实机验证的独立候选，
不把A/F2/F11等光源谱类别随意按猜测色温混合。

14:34准备额外的“停发心跳触发USB自动重新绑定”测试时，Android ADB已消失，
Windows也无平板USB实例；脚本在首次身份读取停止，没有再次刷写。
Windows只读PnP重新扫描请求因非管理员权限被系统拒绝，未改驱动/电源设置。
自动重新绑定的故障注入检查因此**尚未执行**；不宣称该路径已实机覆盖。
当前原厂恢复状态保持有效，醒后先拔插恢复ADB，再做人工画面比较。

## 2026-11-26 14:23 曝光/Gamma候选实测与预览复核

14:12轮候选曝光采样通过，两个模式均可在30fps得到曝光33116µs，
15fps得到66441µs；后者增益中位数约3.91–4.0。
内核读回曝光3188行，VBLANK与该模式对应，增益码381/384，
与libcamera元数据一致。证据：
`analysis/usb-camera-20261126-141219/candidate-*.json`及`*-sensor-controls.txt`。
`analysis/camera-candidate-runtime-result.json`记录实际使用包的完整哈希。

固定30ms、4倍增益、白平衡[1.8,1.55]、15fps条件下，每组60帧：
Gamma2.2的Y分位数p1/p50/p99=42/79/145；
原厂LOG曲线=23/60/150。说明此样本暗部降低且亮端未整体压暗，
不是已经完成人工画质验收，也未改BLC。Gamma日志明确确认候选表启用。

静音PCM三秒成功，功放与耳机输出关闭，不加载旧clock-test模块；
clk_i2sout在PCM前/中/后使能计数0/1/0、频率12.288MHz，
由simple-audio-card,codec持有。新MCLK管理还需人工听音复测。

**预览复核更正：** 13:32和14:12两轮预览日志都是
`Failed to set pipeline to PAUSED`，结尾kill又提示进程不存在。
无人值守时尚未登录m10桌面，不能仅凭Phrog显示或启动命令返回PID
认定m10的Wayland预览可用。已更正验证脚本为每10秒kill-0、
检查PLAYING并保留失败日志。上述两轮GUI预览不通过，
曝光与Gamma的fdsink无界面采样结果不受这项记录错误影响。
下一轮只在RAM副本加greetd initial_session自动登录m10，并保留原厂恢复。

## 2026-11-26 13:55 无人值守测试更新

两轮 USB 对照测试、第二轮相机采样和两分钟 GUI 预览均完成，
13:38:27 已自动回 Android、恢复原厂 recovery 并校验六启动分区。
详见 `USB-ISOLATION.zh-CN.md`。USB 根因仍未确认。

第二轮曝光结果（末 30 帧中位数，单位 µs）：

| 输出尺寸 / 请求 | 帧周期 | 实际曝光 | 增益 |
|---|---:|---:|---:|
| 640×480 / 默认 | 17569 | 17381 | 16 |
| 640×480 / 30fps | 33324 | 17381 | 16 |
| 640×480 / 15fps | 66649 | 17381 | 16 |
| 2104×1560 / 默认 | 33158 | 32970 | 16 |
| 2104×1560 / 30fps | 33324 | 32970 | 16 |
| 2104×1560 / 15fps | 66649 | 32970 | 16 |

较大模式提高了初始曝光上限，但 15fps 仍没有获得 66ms 实际曝光。
曾有一次进度消息把 66ms 帧周期误述为实际曝光，后已明确更正；
以 `analysis/usb-camera-20261126-133228/exposure-binning.json` 为准。

五档位置的聚合梯度中位数为 153:4.693、224:4.712、320:4.754、
416:4.813、491:4.836，回到 153 后为4.688；对应平均亮度也有变化。
样本存在曝光/噪声/场景混杂，不能据此宣布实际对焦或自动对焦成功。
没有留存图像，用户人工光学验收仍待做。

正在独立 aarch64 buildroot 编译 libcamera v0.8.0 候选：
`LIBCAMERA_M10_DYNAMIC_VBLANK=1` 且传感器 model=imx258 时，
按最大 VBLANK 扩展会话曝光范围，并在每帧保留内核要求的10行曝光余量。
关闭开关时沿用原逻辑；不替换生产 rootfs 的 libcamera。
补丁及哈希在 `artifacts/libcamera-exposure/`，尚未编译完成/实机验证。

原厂 GEIR180235 XML 的 LOG Gamma 表为
`[0,41,98,147,204,293,357,421,478,567,627,684,776,851,922,975,1023]`。
主线 rkisp1 GOC 同为17点 LOG、10bit 输出，已准备独立可选查表候选；
该曲线的暗部提升低于 gamma=2.2，实际改善仍需固定曝光/增益/AWB对照。
没有改黑电平或电量计标定，也没有把曲线差异当作灰雾唯一原因。

## 2026-11-26 13:05 本轮实测更新（优先于下面的历史准备记录）

连接恢复后，独立 lens recovery 已精确写入/读回，原生 #5 内核与镜头 DT 正常启动。
DW9714 `1-000c` 绑定成功；相机 notifier 初始化后出现 `/dev/v4l-subdev5`。
受限控制 153 → 192 → 256 → 153 全部 ACK，证据为
`analysis/lens-ram-control-after-notifier.txt`、`analysis/lens-ram-result.json`。
这证明控制请求通过，不证明实际清晰度变化或自动对焦已经完成。

同一环境的 RAM ext4 桌面已通过哈希验证并启动；USB/SSH 初始连接正常。
加入五档焦点 153/224/320/416/491，root helper 只接受这五个固定值，
常驻程序保持镜头设备打开，最长 1800 秒，结束恢复 153 后关闭。
已确认常驻进程存在；镜头光学效果仍需人工比较。
本轮音频改由 simple-card 管理 MCLK，尚未再次听音验收；
此前用户确认正常的 native #5 音频基线仍单独保留。

曝光短测每组 90 帧，三组都成功结束；末 30 帧结果：

| 请求 | 实际帧周期 µs | 实际曝光 µs | 模拟增益 |
|---|---:|---:|---:|
| 默认 | 17569 | 17381 | 16 |
| 30fps | 33324 | 17381 | 16 |
| 15fps | 66649 | 17381 | 16 |

证据：`analysis/lens-exposure-diagnostic.json`；不保存图像。
说明单独改变帧时长没有放开本轮自动曝光上限。
本地 v0.8.0 `src/ipa/libipa/agc.cpp` configure 以初始 exposure control 最大值
设置 session.maxExposureTime，process 又用它截断 maxFrameDuration。
源码还标有“take VBLANK into account for maximum exposure time”的 TODO。
因此后续先测试较大传感器模式，再考虑正确处理动态 VBLANK 的软件修改；
不能把以上结果写成“已修复曝光”。

约 13:02 USB 再次异常：先看到 RNDIS Error/串口打开报 I/O aborted，
随后 Windows 中该平板 USB 实例消失，SSH、串口均不可达。
此时不知道平板是否仍显示桌面，不据此断言内核崩溃或主机休眠。
13:05 Windows 出现 Unknown USB Device (Device Descriptor Request Failed)。
目前停止依赖 USB 的实机操作，等待重新连接。
当前 recovery 仍为临时镜头测试镜像，恢复需求见 `analysis/device-state.json`；
截止时间最后于 RAM GUI 交接时续为 1800 秒。
`tools/restore_after_camera_test.py` 是限时一小时的主机恢复助手：
只在确认原厂 Android 4.4.83 完整开机后运行既有恢复及六分区校验。
助手状态见 `analysis/camera-test-restore-watcher.json`，不能把“已启动助手”
当成“原厂 recovery 已恢复”。

2026-11-26 12:34（香港时间）。用户提供的 Gemini 建议按线索处理，
没有把其图像评价或预测当作本次实测结论。本工作区没有收到所述两张照片，
不能独立确认它们的前后画质变化。

## 已完成的恢复与保存

平板回 Android 后，12:27 已恢复原厂 recovery 并核对六个启动分区，
见 `analysis/mainline-test-restoration.json`。
12:32 请求下一轮临时镜头测试时，ADB 已无设备，脚本在首个读操作停止，
没有写入镜头测试镜像。当前仍以 `analysis/device-state.json` 为准。

用户确认正常出声的 native #5 音频配置已另存：
`artifacts/audio-validated-native5/audio-baseline.json`。
包含内核、原设备树、MCLK 实验模块、受限功放控制及所用脚本的哈希。
这不是已合入正式 r9 的新发布版本；r9 boot/system 不变。

## 曝光建议：方向合理，必须核对实际生效

现有帧元数据确实出现：

- ExposureTime=17381µs；
- FrameDuration≈17569µs，约 56.85fps；
- 某些时段 AnalogueGain 达到 16，但并不是所有样本都为 16。

当前主线模式是 1048×780；该驱动另有 **2104×1560** 和 4208×3120。
原厂 XML 的 2096×1560 与主线 2104×1560 是不同的模式尺寸，不能混写。

已核对当前 Linux 7.3.6 IMX258 源码：VBLANK 上限为
`IMX258_VTS_MAX - mode.height`，VBLANK 改变时驱动会重设曝光范围。
尚未获得本次实机的完整 VBLANK 控制范围读回，不能称其硬件上限已测完。

准备的 libcamera 控制脚本：

- `artifacts/camera-tuning/imx258-frame-duration-30fps.yaml`
- `artifacts/camera-tuning/imx258-frame-duration-15fps.yaml`

它们只请求 FrameDurationLimits，不强设曝光或增益。
用 cam 的 `--script` 和 `--metadata` 对照，确认帧时长、曝光时间及增益变化，
再决定是否需要选择 2104×1560 传感器模式。
libcamera 的内部最大曝光限制也需核对；
请求 66ms 帧周期不等于曝光一定延长到 66ms。

不承诺增益必然降至 2–4 倍，也不把增益下降等同于对焦、反差和颜色已修复。
较长曝光的运动模糊同样需要人工验收。

## 黑电平、Gamma、室内 CCM

原厂 GEIR180235 的 BLS 为 256/257 一类数值；
libcamera 当前元数据的四路 4096 使用不同尺度。
当前代码把 16bit 标度转换到 ISP 标度后再写寄存器，
不能直接把“256 对 4096”理解成扣黑相差 16 倍。

只有先固定照明/场景、并由用户遮挡镜头取得暗场统计后，
才能判断是否需要更改 BLC；目前没有写入新的黑电平或校准。

原厂 A、F11、F2 等室内数据确实存在，但光源光谱类别和色温不是一回事；
不能把不同荧光灯矩阵仅按猜测色温排序后盲目插值。
目前实际接入的是 D50/D65/D75 日光矩阵，视觉改善尚未独立确认。

Gamma 单项增加至 2.2 后，用户反馈略亮但灰白。
因此这条试验不记为画质修复通过，后续保持单变量对照并保留恢复入口。

## DW9714：地址和协议已比“常见地址”更明确

原厂板级 XML：

- DW9714，I²C bus 1；
- GPIO2_PA5 高有效电源使能；
- GPIO2_PA6 低有效 PWDN；
- start=15、rated=48、stepmode=13。

原厂 AArch64 IMX258 库反汇编还确认：

- 创建马达上下文时默认 8bit 地址为 `0x18`，候选 7bit 地址为 `0x0c`；
- 位置指令由 10bit DAC 值左移四位，再并入 stepmode；
- 初始化时发送四个两字节字：`eca3`、`a10f`、`f200`、`dc51`，
  前三次之间各等待约 5ms；
- 初始化结束调用的原厂 focus=64 映射为保守的起始 DAC，而不是 DAC=64。

12:28 在 Android 做了单地址、单次两字节纯读取，地址 0x0c 有应答，返回 00 00。
没有向马达发送 I²C 数据，没有开启相机应用或变更电源 GPIO。
该应答不是芯片 ID，也不是镜头已移动的证据。

证据：

- `analysis/vcm-vendor-protocol.json`
- `analysis/vcm-android-passive-read.json`
- `analysis/vcm-android-readonly-context.json`
- `analysis/camera-stock-extracted/IMX258-aarch64-full-disasm.txt`

## 独立镜头实验已构建，尚未刷入/运行

目录：`artifacts/lens-experiment/`。

- `android-lens-test.img`：使用已通过 GUI 的 native #5 内核；
  独立 DT 补充镜头 gate、PWDN 和 IMX258 `lens-focus`。
- `dw9714.ko`：基于当前主线驱动的本地受限实验版本，
  加入已恢复的原厂初始化字，用户控制范围仅 153–491，默认 153。
  仅允许带 M10 镜头实验标记的设备树。
- `m10-lens-control-smoke`：保持 subdev 打开，依次请求
  153 → 192 → 256 → 153；不是全行程扫焦。
- 驱动 runtime suspend 仍使用主线的渐进归零/断电行为；
  限制的是用户位置范围，不宣称所有内部动作都处于 153–491。
- DT 同时为 simple-card 的 codec 子节点显式声明 MCLK，
  用于验证由声卡框架正常开关时钟，取代常驻临时时钟模块。

编译、DTC 和镜像解包校验通过。未在平板运行；
位置请求 ACK、实际光学变焦清晰度和自动对焦需分别验收。

连接恢复后，下一步是先做 90 秒硬件看门狗保护下的镜头驱动绑定和小幅控制，
结束返回 Android 并恢复原厂 recovery。只有这个测试通过，才整合到 GUI。
工具入口：

```powershell
python .\m10-mainline\tools\flash_recovery_test.py .\m10-mainline\artifacts\lens-experiment\android-lens-test.img --write --reboot-recovery
python .\m10-mainline\tools\test_lens_ram.py
```

测试后正常返回 Android，运行 `tools/await_android_restore.py`，
确认原厂 recovery 和六启动分区恢复。

## USB 仍未解决

用户反馈 Linux 中手动重新绑定 gadget 无法恢复；本轮又观察到 Android ADB
短暂恢复后再次消失，因此不能把全部掉线都归因于 Linux GUI 交接。
一次已明确记录的 Windows 主机休眠与其他断线需要分别处理。
目前不推进 eMMC 永久安装。下一轮需持续记录主机电源事件、USB 状态、
平板系统休眠/USB runtime PM 与连接保持情况。
