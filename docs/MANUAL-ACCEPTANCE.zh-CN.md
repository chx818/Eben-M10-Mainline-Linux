# M10 人工验收与 eMMC 首启准备

## 2026-11-26 16:02 非相机工作

相机按用户决定暂停，保留已测候选供以后使用。
独立RAM实验已通过实际硬件watchdog复位进入原厂recovery和六分区校验；
原厂rec安装与完整回滚只读预检通过。正式eMMC首启保护仍待整合，
安装脚本不会把独立RAM成功当作正式候选保护通过。
USB双角色/XHCI候选已通过设备模式启动和RAM传输，
真实Host测试需OTG转换线与键盘/U盘、并完成VBUS控制接线。
16:01:54已恢复Android及原厂recovery、六分区一致。
说明见`FIRSTBOOT-RECOVERY.zh-CN.md`与`USB-OTG.zh-CN.md`。

## 2026-11-26 15:18 当前人工验收

修正版RAM USB监测已通过受控停心跳60秒、一次自主重新绑定和新SSH恢复，
15:13:56原厂恢复与六分区校验完成。随后重新启动人工相机验收：
已自动进入m10桌面，并打开原厂Gamma后摄预览、确认PLAYING及进程存活。
当前仍为临时recovery+RAM根，约15:28自动回Android并由主机恢复原厂recovery。
人工重点为同一文字场景的灰雾/亮度、五档焦点清晰度差异；
自动对焦、前摄与永久USB修复没有宣称通过。
入口与步骤见`CAMERA-ACCEPTANCE.zh-CN.md`。

2026-11-26。用户要求直接做 Linux 人工验收，跳过 Android 基线测试。
音频和相机使用独立、带看门狗的 RAM 实验环境，不写 Linux boot/system。
下表结果尚待用户确认，程序检测到设备或完成数据传输不代表人工验收通过。

| 检查 | Android 基线 | Linux |
|---|---|---|
| 后摄预览、方向、近/远物对焦 | 跳过 | 已收帧；可操作预览和画质待准备/验收 |
| 前摄预览、方向、亮度/颜色 | 跳过 | 已收帧；可操作预览和画质待准备/验收 |
| 扬声器实际听音与音量键 | 跳过 | 仅静音 PCM 已通过，实际路由待验证 |
| 麦克风录音与回放 | 跳过 | 待适配/验收 |
| 耳机播放及插拔切换 | 跳过 | 待验证 |
| 笔拖动与手写 | 跳过 | 坐标已通过，应用体验待验收 |

无需重复原厂相机、音乐和录音机测试；先前打开过原厂相机，没有由电脑触发拍摄。
程序传输成功不代替实际听音、画面和应用体验验收。

## 当前 Linux 验收准备状态

12:34 更新：用户因 USB 再次报未知设备已回到 Android。
12:27 已恢复原厂 recovery 并通过六启动分区校验；
DW9714 候选地址 0x0c 的纯读取有应答，原厂库的初始化字和 DAC 转换已恢复。
已构建独立受限镜头实验，但后续 ADB 再次消失，首次预检读取即停止，
新镜头镜像没有写入。曝光控制脚本和已通过的音频基线已另存。
见 `CAMERA-EXPOSURE-FOCUS.zh-CN.md`。

12:06 更新：Gamma 单项测试稍微变亮，但用户仍反馈灰白、低反差。
已采集控制/帧元数据和无图像保留的 NV12 直方图；
随后只加入板级专用 XML 的日光 Ccm，帧元数据确认原厂矩阵已生效。
当前等用户在固定照明和相同场景下确认视觉变化，不记为画质通过。
元数据还显示当前小尺寸模式约 56.85fps、曝光上限约 17.38ms，
下一步需核对室内帧率/曝光策略与镜头控制。详见 `STOCK-CAMERA-CONFIG.zh-CN.md`。

11:40 更新：用户确认 libcamera 预览已不绿，但画面明显过暗、没有对焦。
已从原厂 system 只读提取 23 个相关文件并比对，板级配置选择
`IMX258_GEIR180235_OTP.xml`，镜头马达为 DW9714，当前没有 lens 驱动。
当前 libcamera IMX258 基线未启用 Gamma，原厂专用调参有非线性 Gamma；
已准备只增加 Gamma 的可回滚候选，尚未实测亮度。
详见 `STOCK-CAMERA-CONFIG.zh-CN.md` 和 `analysis/camera-stock-parameters.json`。

11:22 更新：用户确认外放声音正常，后摄有画面但偏绿。外放听音通过仅适用于当前
native #5 RAM 配置（真实 ALSA 输出 + 路由/差分设置 + codec MCLK 使能），
耳机、麦克风和正式 r9 尚未据此通过。

后摄此前走直接 v4l2src 取帧，没有 ISP 统计/参数算法闭环。
已将 ABI 匹配的 cam 和 libcamerasrc 放入 RAM，cam 实际枚举到 IMX258，
rkisp1 IPA 加载现有 `imx258.yaml`，自动曝光与 grey-world AWB 算法选中。
120 帧 640×480 NV12 采集到 fakesink 通过。
桌面“后摄预览（实验）”改用 libcamerasrc，已进入 PLAYING，
当前等待用户复核绿色是否消失/减轻。

现有调参不是 M10 镜头标定；日志仍报告 sensor delays 默认值、缺少手动色温
增益曲线、LSC 表不支持缩放等限制。不能据此认定画质、对焦或双摄适配完成。
没有保存图像/视频，也没有修改正式 boot/system 镜像。

证据：`analysis/libcamera-manual-enumeration.txt`、
`analysis/libcamera-3a-smoke-test.txt`、`analysis/manual-libcamera-preview-request.json`。

11:11 更新：独立 native 内核 #5 已通过完整 RAM GUI、SSH、真实 PulseAudio
ALSA sink、ALSA PCM/HR 定时器、MP3 解码及普通用户的后摄 8 帧采集。
COM3/RNDIS 当前正常枚举。实际听音与画面仍待用户确认，不能记为已通过。

- 后摄实验预览已在 Wayland 进入 PLAYING。普通 Snapshot 应用的自动发现/相机服务
  整合仍未验收；当前可操作入口为“后摄预览（实验）”。
- 声音输出、DAC/LOUT、差分输出和功放路由已开启，但 codec 声明的 MCLK
  `clk_i2sout` 在播放时准备/使能计数仍为 0。使用匹配当前内核的可卸载实验模块，
  经 clock API 开启已有 MCLK 后，计数为 1、频率为 11289600 Hz；
  没有改频率、电压或充电参数。已再次完整播放 12 秒测试 MP3，听音待确认。
- 测试限时仍为 30 分钟，可用桌面入口延期。测试镜像临时占用 recovery，
  Android boot/system、userdata 与正式 r9 镜像没有被替换。

证据：`analysis/manual-native-runtime-result.json`、
`analysis/manual-audio-clock-enable.json`、`analysis/native-audio-after-mclk.txt`、
`analysis/manual-camera-preview-request.json`。

10:44 更新：保留现有 USB gadget 的 RAM 交接方案已通过 GUI 和 SSH 登录，
但稍后仍复现 Windows USB Code 43，长期连接尚未通过，不能据此永久刷写。
运行中的 m10 已有 audio/video 组权限。实际诊断发现：

- PulseAudio 只能提供 Dummy Output，真实 ALSA sink 在软件参数初始化阶段报 ENOENT；
  日志同时明确指出内核没有高精度定时器，配置也未启用 PCM 定时器。
  独立 `manual-native` 内核正在补齐相关支持，尚未实机验证。
- 原功放跟随程序错误依赖当前未启用的 verbose PCM procfs，导致始终关闭输出；
  RAM 测试改为仅在用户明确选择外放模式时限时开启，模式关闭/回退时关闭。
- 原厂 `tinymix.txt` 的 LOUT DIFF 为 On，主线默认未恢复该位；
  当前独立实验已通过 codec regmap 恢复，并准备在新内核中公开对应 mixer 控件。
- 后摄传感器报告 SRGGB10，而 CSI/ISP 固定为 SBGGR10，导致 STREAMON EPIPE。
  同步传感器实际 Bayer 排列后，m10 用户的 GStreamer 已通过 8 帧 640×480 YUY2
  输出到 fakesink。仍未完成屏幕预览和人工画质验收。

最终诊断状态见 `analysis/manual-gui-result.json`。

10:04 更新：按用户要求改为完整 RAM 图形系统自由验收。
已传输并校验桌面 ext4，将本地生成的 12 秒 MP3/WAV 放入 `/home/m10/Music/`，
安装“测试音乐（MP3）”“外放模式”“耳机模式”“静音功放”“后摄预览（实验）”
及“延长测试 30 分钟”桌面入口。v4l2src、waylandsink 插件和脚本语法检查通过。
已请求 PID 1 切入桌面，但截至 10:07 USB ACM/RNDIS 尚未重新出现，
因此图形启动、实际出声和预览均未验收；需要用户报告屏幕现象。
后续以 `analysis/manual-gui-result.json` 为准，不以已发出启动请求代替启动成功。

独立镜像 `artifacts/manual-experiment/android-manual-rear.img` 已临时写入 recovery，
并成功进入 RAM Linux。主线声卡、1536×2048 的 `rockchipdrmfb`、GPIO0_B3
功放默认关闭控制、活动硬件看门狗均已确认。

音频工具、低电平左右声道测试 WAV、GPIO-v2 限时功放控制和 framebuffer
相机预览程序已编译并传入平板 RAM。
实际播放命令执行前，Windows 的 ACM 串口和 USB 网卡消失：
**尚未播放提示音，也尚未运行可视相机预览，不能记为听音或画质通过。**
当前需要恢复 USB 连接并确认平板画面；状态以 `analysis/manual-linux-session.json` 为准。

恢复连接后的工具顺序：

1. 使用 `tools/test_audio_playback_ram.py` 配置已枚举的 RT5651 路由并进行一次短听音。
2. 使用 `tools/test_camera_isp.py` 载入匹配的后摄/ISP 模块。
3. 使用 `tools/start_camera_preview.py` 进行约两分钟的屏幕预览。
4. 根据人工结果修正路由/方向/画质，再安排前摄、耳机与麦克风。
5. 测试结束返回 Android，执行 `tools/await_android_restore.py` 恢复原厂 recovery，
   确认六个启动分区校验。

音频每次仅播放 5 秒；功放控制程序上限 12 秒，外围有更短任务超时及硬件看门狗。
相机帧直接送入显示程序，不落盘。正式 r9 boot/system 镜像没有因此被替换。

## 外设清单校正

- 用户确认本机没有 TF/microSD 卡槽，移除 TF 卡槽适配和 SD 救援启动假设。
- USB Host/OTG 为重点待办；当前固定 gadget，角色切换将失去 USB 调试，
  必须先准备独立的超时回退，再验证外接设备、供电和插拔。
- eMMC 已识别和读取，不代表永久 Linux 首启或写入可靠性验收完成。
- SoC TSADC 及硬件过温关机配置已启用；电池充电温控和动态策略仍待验收。
- 固件保留的充电寄存器并未被清空，“未接管完整策略”不等于没有任何硬件充电保护。
- DDR 856MHz 为观测样本，不能当作恒定锁频或带宽瓶颈的结论。
- DTS 节点只提供接线线索，不能单独证明某外设、实体接口或启动能力存在。

## eMMC 安装前的结论

已具备原厂 boot/system/recovery 备份、匹配 r9 镜像、物理分区检查、
RAM ext4 完整启动及 USB SSH 证据，以及保留原厂 recovery 的分块写入/读回脚本。
外围全部适配完毕不是 eMMC 安装的必要条件。

仍建议先补足以下首启保障，再执行永久安装：

1. 使用已验证的稳定配置，不把尚未整合的相机、GPS、无线实验同时纳入首启。
2. 为 eMMC 首启设计并实测“失败返回原厂 recovery”的保护。
   当前正式 initramfs 只有部分错误分支会请求 recovery，这条路径尚无实机验收；
   正式 boot 没有启用诊断镜像的截止时间守护进程。
3. 不能照搬现有 RAM 测试的“超时 normal 返回 Android”：
   覆盖 system/boot 后，normal 已是 Linux，不能再依赖原厂 Android 回退。
   硬件看门狗复位的启动模式、正常失败重启及取消保护都需要分别设计/验证。
4. 首启保护不能照搬 RAM 专用的直接重启实现；
   eMMC 根需要处理正常写回/卸载，另保留真正死机时的硬件超时。
5. 正式写入前在原厂 recovery 重新做安装和完整回滚预检，
   确认稳定 USB、供电、电脑不会休眠，并把原厂备份另存一份。
6. 刷入后验收真实根设备、USB/SSH、写入后重启仍保留文件、正常重启/关机；
   通过后再撤掉临时首启保护，并逐步整合其他外围。

当前没有因这些准备写入 Linux boot/system，也没有把用户咨询视为永久刷写授权。

## 2026-11-26 13:05 镜头与曝光续测

- 独立 lens recovery 精确读回通过；DW9714 驱动绑定并生成 `/dev/v4l-subdev5`。
- 153 → 192 → 256 → 153 受限指令全部 ACK；光学效果和自动对焦未验收。
- RAM ext4 桌面完整哈希验证后启动，初始 SSH/USB 可用；五档焦点常驻程序已启动。
- 默认/30/15fps 各 90 帧完成，帧周期分别 17569/33324/66649µs，
  实际曝光均 17381µs、末 30 帧增益均16；仅降帧率未解开本轮曝光上限。
- 约 13:02 RNDIS/ACM 异常；13:05 Windows 报设备描述符请求失败，暂无法继续实机操作。
- 临时镜头 recovery 尚待恢复；启动一小时限时助手，在原厂 Android 完整开机后自动恢复、
  校验六启动分区。是否完成必须读取恢复结果，不能以助手已启动替代。
- Android boot/system/userdata/引导器未被本轮修改；正式 r9 保持原样。
