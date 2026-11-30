# M10 前后摄：独立主线实验

2026-11-26：后摄 IMX258 和前摄 GC2375 分别完成主线 CSI/rkisp1 的 8 帧采集测试。
输出均为 640×480 YUYV，每帧 614400 字节，连续序号和时间戳均已记录。
数据全部丢弃到 `/dev/null`，未保存照片、视频，也未做画质验收。

## 上午 RAM 图形验收进展

11:28 用户确认 libcamera 预览已不绿，但明显过暗、无对焦。
原厂包提取确认专用 GEIR180235_OTP 调参和 DW9714 马达配置；
当前缺 Gamma 算法的对照候选已准备，尚未实测，镜头驱动仍待适配。
参数来源、可逆亮度测试和马达限制见 `STOCK-CAMERA-CONFIG.zh-CN.md`。

2026-11-26 11:17 用户确认后摄可以显示画面，但直接 V4L2 预览偏绿。
后续加入匹配的 libcamera 0.8.0 cam/libcamerasrc，实际枚举 IMX258，
rkisp1 IPA 加载现有 `imx258.yaml`，自动曝光和 grey-world AWB 已选中；
120 帧 640×480 NV12 到 fakesink 通过，新 Wayland 预览进入 PLAYING。
绿色修复效果仍待用户复核，既有 tuning 不视为 M10 镜头专用标定。
这是独立 native #5 RAM 图形系统的进展，正式 r9 未包含。

日志仍提示 sensor delays 使用默认值、缺少手动色温增益曲线、LSC 表缩放限制；
自动对焦、准确颜色和双摄切换仍待适配。
参见 `MANUAL-ACCEPTANCE.zh-CN.md` 和
`analysis/manual-libcamera-preview-request.json`。

## 与正式系统的关系

实验镜像是 RAM 诊断环境，不是带桌面的最终相机系统。
正式 r9 boot/system 镜像不含这些实验设备树，不要把实验通过理解为桌面相机应用已经可用。
前后摄是两套互斥启动配置，使用共享电源、复位/待机选择和 CSI 通道；
需要实现板级互斥切换后才能合理地在同一系统里公开两颗相机。

## 后摄

- IMX258，原厂 HAL 和芯片 ID 均确认，I2C `1-0010`，24MHz，4 条 MIPI 数据线。
- 使用当前主线 IMX258 驱动。
- 实验设备树：`kernel/rk3399-m10-camera-test.dts`。
- 实验镜像：`artifacts/camera-experiment/android-camera-id-test.img`。
- 证据：`analysis/rear-camera-stream-result.json`、`analysis/camera-yuyv-stream-probe.txt`。

## 前摄

- GC2375，原厂 HAL 与实机 ID `0x2375` 确认，I2C `1-0037`，24MHz，1 条 MIPI 数据线。
- Rockchip 官方 4.19 GC2375H 驱动提供 GPL 寄存器参考，下载源和 SHA 在
  `upstream/gc2375-reference/manifest.json`。
- 当前 V4L2 API 的固定模式实验适配：`kernel/gc2375-m10-test.c`，
  寄存器序列 `kernel/gc2375-m10-regs.h`，限定 M10 实验 compatible。
- 实机确认 1600×1200 固定输入、ISP 缩放输出 640×480 YUYV，
  8 帧测试时间戳约 30fps；不是完整画质/性能评测。
- 实验设备树：`kernel/rk3399-m10-front-camera-test.dts`。
- 实验镜像：`artifacts/camera-experiment/android-front-camera-test.img`。
- 证据：`analysis/front-camera-stream-result.json`、`analysis/front-camera-stream-probe.txt`。
- 无 OTP、校准或持久写入；尚无自动曝光/白平衡、镜头控制和完整 libcamera 控制接口。

## 复现底层测试

以下在 Windows 的 `m10_dump` 目录执行。必须先在 Android 中连接 root ADB，并保有原厂备份。
脚本临时替换 recovery，保留 Android boot/system；测试结束后必须恢复原厂 recovery。
不要与正在运行的其他 recovery 测试交错执行。

后摄：

```powershell
python .\m10-mainline\tools\flash_recovery_test.py .\m10-mainline\artifacts\camera-experiment\android-camera-id-test.img --write --reboot-recovery
powershell -NoProfile -ExecutionPolicy Bypass -File .\m10-mainline\windows\capture-linux-serial.ps1 -WaitSeconds 60
python .\m10-mainline\tools\test_camera_isp.py
python .\m10-mainline\tools\test_camera_stream.py
```

前摄：

```powershell
python .\m10-mainline\tools\flash_recovery_test.py .\m10-mainline\artifacts\camera-experiment\android-front-camera-test.img --write --reboot-recovery
powershell -NoProfile -ExecutionPolicy Bypass -File .\m10-mainline\windows\capture-linux-serial.ps1 -WaitSeconds 60
python .\m10-mainline\tools\test_camera_isp.py --front
python .\m10-mainline\tools\test_camera_stream.py --front
```

每条命令成功后再继续。测试镜像启动即有 30 分钟总截止时间；
模块加载和数据流阶段另设更短截止时间，硬件 watchdog 独立兜底。
实验数据流日志在平板 `/run/camera-stream.log`，工具不会保存帧画面。

完成后可以等待最近设置的截止时间自动回 Android，或从串口执行 `/bin/m10-reboot-normal`。
回到 Android 后：

```powershell
python .\m10-mainline\tools\finish_test_restore.py
```

后续重点：双摄选择的板级互斥电源设计、libcamera 的传感器控制/调参、
白平衡/曝光、后摄对焦、画面方向、真实画质和桌面相机应用。
