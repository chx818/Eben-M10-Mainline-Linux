# M10 夜间自主适配记录

开始时间：2026-11-26 00:49（香港时间）。

用户授权在其休息期间自主推进后续工作，并要求可能死机的测试配备定时重启。

## 边界与基线

- 保留 Android boot/system、userdata、原厂 recovery 和引导器；临时 recovery 测试结束后恢复。
- 不写电量计校准、数据闪存和学习参数；不无依据地改充电电流、DMC 频点或电压。
- 原厂完整备份、r7 实测记录和安装/回滚只读预检已存在。
- 已将完整 r7 内核、DTB、boot/rootfs 镜像及校验清单冻结到 `artifacts/validated-r7/`。
- 目标是完成可自动完成的调查、修复和验证；人工听音、手写手感、插拔配件等保留为人工验收项。

## 当前阶段

1. Android root ADB 正常，原厂 recovery 已恢复，六个启动分区此前校验一致。
2. #19 已启用 DesignWare 硬件看门狗，默认不启动；#17 完整基线保留不动。
3. 第一次硬件超时进入充电模式，需要用户手动开机；已记录，不算无人值守回退通过。
4. 仅对 M10 的 DT 显式 opt-in，在现有 reboot-mode 驱动中预置易失 normal 标记，
   并补齐 watchdog 复位线。第二次硬件不喂狗超时（实际 10 秒）自动回到 Android，
   原厂 recovery 恢复及六分区校验通过。
5. 守护进程喂狗、20 秒截止时间触发 RESTART2(normal) 的流程也通过并自动回到 Android，
   原厂 recovery 恢复及六分区校验通过。
6. 后续 RAM 诊断自动启用 30 分钟截止时间与独立硬件 watchdog；
   watchdog 是否覆盖特定深度休眠、总线锁死等故障仍须单独验证，不声称覆盖所有故障。

## 待办顺序

1. 硬件看门狗、测试截止时间和自动恢复。
2. 启动服务/权限状态、生产串口登录、关机/恢复路径。
3. 电量来源与充电状态、无线硬件、音频和相机硬件身份。
4. 性能的只读基线与限定时间的对照测试，有证据后决定持久修复。
5. 更新镜像、日志、SHA 清单与恢复说明。

出现人工阻塞时记录实际设备状态、最后一个成功步骤和用户下一步操作，不循环尝试同一重启。

## 02:32 阶段结果

- 看门狗：硬件超时自动回 Android、20 秒正常截止时间、运行中缩短截止时间、
  magic close 停止并重新启动均通过。诊断镜像默认 30 分钟截止时间；每项风险操作设更短时限。
- r8/#23：完整 RAM ext4 PID 1、OpenRC、图形进程和全新 USB/SSH 通过。
  原厂 recovery 可在 Linux RAM 根里校验物理位置后恢复，64MiB 全量读回 SHA 一致；
  随后 RESTART2(recovery) 自动出现原厂 recovery ADB。安装/回滚只读预检通过。
- 生产串口：`m10` 的账号密码登录通过，保留正常 getty，不向正式系统安装免密 root 调试 shell。
- 权限：polkit 开机归 OpenRC 管理的修正已实测通过；实际权限查询正常。
  ModemManager 同类激活竞态在 r9 调整启动顺序，尚待 r9 首启复测。
- 性能：EGL 明确是 Mali-T860 MC4/Panfrost；主线 DDR 样本为 856MHz。
  2K 离屏 shader 短测中 CPU performance 改善很小，已恢复 schedutil；
  不设全局高频、不覆写全局 GTK 渲染器。
- 电量：Android 同一时刻 BQ SOC=80%、UI=100%，证实两套算法存在差异。
  不改校准。主线缺外部供电设备；只读 RK818 模块已在实验内核加载/卸载成功，
  能报告 USB ONLINE=1，不写充电寄存器。r9 正打包为常规模块。
- 无线：补齐时钟、GPIO、serdev 后，SDIO 实际探测失败；
  蓝牙 HCI 驱动绑定、LPO 使能、使能脚拉高后仍超时，未读到硬件身份。
  不能断言模块不存在，也未盲装固件/校准文件；实验设备树不进入正式候选镜像。
- 后摄：Android HAL 确认 IMX258；从原厂 XML、预览状态和传感器库还原接线。
  主线传感器 ID/地址 `1-0010` 通过，ISP 媒体链路注册。
  统一 YUYV 格式后完成 8 帧 640×480、每帧 614400 字节的连续缓冲出队，
  全部丢弃到 `/dev/null`。画质、3A、对焦及桌面应用未验收，仍是独立实验内核。
- 前摄：Android HAL 确认 GC2375；当前内核源码没有该传感器驱动，未声称可用。
- 音频：声卡/PCM 设备及 mixer 已采集；夜间未播放扬声器测试音，听音仍须人工验收。

r7、r8、#19 看门狗和后摄 ID 实验的证据分别冻结在 `artifacts/validated-r7/`、
`artifacts/validated-r8/`、`artifacts/watchdog-k19/` 和 `artifacts/camera-chipid-validated/`。
02:32 平板处于 Android，原厂 recovery 已恢复。r9 本地构建中，后续状态以实时 JSON 为准。

## 02:57 后续结果

- r9/#24 全系统 RAM ext4、图形进程及 USB SSH 已通过。
  polkit、ModemManager、蓝牙服务均为 started；供电模块自动加载，
  UPower 外部电源 online=yes、on-battery=no。BQ 仍忠实报告自身电量和实际充放电方向。
- 48kHz/S16_LE/双声道、两秒数字静音 PCM 传输成功，扬声器功放在前后检查中保持关闭。
  生产串口账号密码登录再次通过。没有进行麦克风录音或扬声器听音验收。
- 正式 ext4 的软件源本来已经清除了构建路径；RAM 副本来源目录仍有构建路径，
  已在导出工具中统一二者配置。为匹配最终导出，重新生成验证副本，最后验收尚在进行。
- 找到 Rockchip 官方 4.19 的 GPL GC2375H 参考，基于其 24MHz/一通道寄存器序列，
  新增当前 V4L2 API 的 M10 专用固定模式实验驱动。
  单独的前摄设备树在实机读到 `0x2375`，并连续收到 8 帧 640×480 YUYV、
  每帧 614400 字节的 ISP 输出，测试约 30fps；数据全部丢弃。
  该驱动没有 OTP/校准写入、自动曝光或白平衡实现，未进入正式 r9 镜像。
- 前后摄实验是不同的独立启动配置。共享电源、复位/待机和 CSI 的双摄动态切换，
  相机应用接入、3A、画质和对焦均未验收，不宣称完整双摄可用。
- 相机实验结束后自动返回 Android并恢复原厂 recovery；最后将只保留正式候选包与清晰的实验说明。

## 03:05 收尾状态

- 最终匹配的 r9 RAM ext4 再次通过 PID 1、图形进程、USB/SSH、三个服务、
  自动加载供电模块及无构建源路径检查；UPower 外部电源在线，并观察到真实 charging 状态。
- 从 RAM Linux 恢复原厂 recovery、全量读回后进入原厂 recovery ADB，
  最终镜像对的安装和完整 Android 回滚只读预检均通过。
- 返回 Android 并确认启动完成；六个原厂启动分区 SHA 一致。
  检测到 recovery 已是完整原厂 SHA 时跳过了重复写入。
- `artifacts/full/SHA256SUMS`、`install-manifest.json` 和 `analysis/final-delivery.json`
  已生成，记录精确镜像对和未执行永久安装这一事实。
- 正式候选 r9 不含相机实验节点，前后摄的 ID、图形链路与 8 帧采集结果
  独立保存在 `analysis/*camera*result.json` 和 `CAMERA-EXPERIMENT.zh-CN.md`。
- 本轮自动可逆工作到此收尾；未永久替换 boot/system，未改 userdata、引导器或电量计校准。
  无线实装、听音、手写手感等需实物/人工确认，相机 3A/应用整合、休眠和动画优化仍是后续任务。
