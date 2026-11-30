# 原厂相机配置提取与对照（2026-11-26）

已从本地原厂 `system.img` 只读提取 23 个相机相关文件。每个文件均通过
debugfs 独立读取进行逐字节比对，并记录 SHA-256。没有挂载或修改原厂镜像，
也没有读写相机 OTP、EEPROM 或平板分区。

提取目录：`analysis/camera-stock-extracted/`。
完整文件来源与校验：该目录中的 `manifest.json`。
结构化参数对照：`analysis/camera-stock-parameters.json`。

## 后摄的正确模组配置

原厂 `/system/etc/cam_board.xml` 指定：

| 项目 | 原厂值 |
|---|---|
| 传感器 | IMX258 |
| 模组名 | GEIR180235_OTP |
| 对应调参文件 | `/system/etc/IMX258_GEIR180235_OTP.xml` |
| I²C | 总线 1，100kHz |
| 传感器时钟 | 24MHz |
| MIPI | 4 lanes，RAW10 |
| 安装方向 | 90° |
| 镜头马达 | DW9714 |
| 原厂马达驱动方式 | BuiltInSensor |
| 马达电源使能 | GPIO2_PA5，高电平有效 |
| 马达 PWDN | GPIO2_PA6，低电平有效 |
| 电流参数 | start=15，rated=48，vcmmax=100，drivermax=100 |
| 马达步进模式 | stepmode=13 |

这是固件板级配置的选择，尚未通过读取模组 OTP 单独确认实装批次。
`IMX258.xml` 和 `IMX258_GEIR180236_OTP.xml` 也存在于系统包，
不能因同属 IMX258 就混用它们。

## 对画面过暗的实际线索

当前 libcamera 的 IMX258 基线仅启用 Agc、Awb、BlackLevelCorrection、
LensShadingCorrection，没有 GammaOutCorrection。

原厂 GEIR180235 专用 XML 则包含：

- AEC SetPoint=65，5×5 加权测光，最大增益字段 aFpsMaxGain=16；
- 非线性 LOG Gamma 输出曲线，共 17 个点，范围 0–1023；
- 每种分辨率的黑电平、AWB 光源与手动增益、色彩矩阵；
- 28 组镜头阴影表，包含 2096×1560、4208×3120，两档渐晕配置及多种光源。

原厂 Gamma 点：

```text
0 41 98 147 204 293 357 421 478 567 627 684 776 851 922 975 1023
```

缺少 Gamma 是值得先做单变量对照的亮度线索，尚不能据此断言全部暗部问题已定位。
曝光上限、帧周期、黑电平以及调参是否匹配仍需在运行中核对。

## 已准备的可逆亮度对照

`artifacts/camera-tuning/imx258-gamma-only-test.yaml`：
保留当前基线全部参数，只增加 libcamera 原生 `GammaOutCorrection`，
使用其标准默认值 gamma=2.2。原基线也单独保存在同目录。

这不是把原厂 17 点曲线直接套进 YAML；原厂 XML 和 libcamera 的配置结构、
数值尺度及算法接口不同，完整转换需要逐项核实。
Gamma 单项候选已在 RAM 中运行。用户确认稍微变亮，但仍明显灰白、低反差；
因此不能把增加 Gamma 当作画质修复完成。

## Gamma 后续诊断与原厂色彩矩阵对照

2026-11-26 中午，已在运行中的 libcamera 读取控制和 90 帧元数据，
同时对另一次 NV12 采集进行亮度、色度直方图汇总；没有保存画面。
实际报告曝光时间 17381µs、帧时长约 17569µs（约 56.85fps），
Gamma=2.2、黑电平元数据为四路 4096。需要继续验证室内曝光时间上限。

当前原基线没有 Ccm 算法。已从本机板级选择的
`IMX258_GEIR180235_OTP.xml` 读取 D50_100、D65_100、D75_100 的 3×3 矩阵，
映射至对应日光标称色温；三个原厂偏移均为 0。
候选 `artifacts/camera-tuning/imx258-stock-ccm-test.yaml` 只在已试 Gamma
配置上增加 Ccm，未同时修改曝光、黑电平、LSC、Gamma 或对焦。

RAM 预览已启动，随后元数据实际出现与原厂 D50_100 一致的
ColourCorrectionMatrix，确认矩阵生效；视觉效果尚待用户确认。
两个时点的亮度统计不能作为受控前后画质比较，因为拍摄场景和照度未固定。
后一次元数据中模拟增益达到 16，需同时排查场景过暗/遮挡及曝光时间限制。

恢复到加入 Ccm 前的 Gamma 配置：

```powershell
python .\m10-mainline\tools\trial_stock_ccm_live.py --restore
```

证据：`analysis/camera-stock-ccm-trial-build.json`、
`analysis/camera-stock-ccm-trial.json`、`analysis/camera-tone-before-ccm.json`、
`analysis/camera-tone-diagnostic.json`。

Gamma 暗部与原厂曲线的离线对照见
`analysis/camera-gamma-curve-comparison.json`；其中 LOG 横轴对应关系尚待进一步核实，
不能视为完整的原厂 Gamma 转换。

Linux 桌面 USB SSH 恢复后，可用：

```powershell
python .\m10-mainline\tools\trial_camera_gamma_live.py
```

脚本限定 `/dev/loop0` RAM 根、M10 实验设备树与活动硬件看门狗，
确认当前基线和候选 SHA 后才修改 RAM 中的调参文件并重开预览。
回滚：

```powershell
python .\m10-mainline\tools\trial_camera_gamma_live.py --restore
```

它不改对焦，不写 eMMC，不改原厂备份。成功启动和实际亮度改善需分别核对。

## 对焦为什么仍不可用

更新：已从实际原厂 ELF 恢复默认 8bit 地址 0x18、四个初始化字和电流/DAC 转换，
并在 Android 对 7bit 地址 0x0c 取得两字节纯读取应答。
受限主线驱动实验已构建，但未运行。后续状态及范围见
`CAMERA-EXPOSURE-FOCUS.zh-CN.md`，详细协议见 `analysis/vcm-vendor-protocol.json`。

当前实验只公开 IMX258 传感器，没有 DW9714 lens 子设备、`lens-focus`
关联和镜头电源控制，所以现有预览无法驱动镜头。

原厂 XML 已提供马达型号、接线、供电时序、电流范围和 AF 策略字段。
原厂 IMX258 传感器库中也包含 FocusSet/Get/Calibrate 回调。
这些信息已提取；下一步需要核实：

1. 实际马达 I²C 地址与原厂发送协议；
2. start/rated 等电流字段到原始 10bit DAC 的转换，不能直接当作镜头位置；
3. 电源/待机脚的实际行为，以及支持限范围运动的镜头驱动；
4. 手动位置控制通过后，再接自动对焦策略和桌面控件。

仅让镜头驱动绑定不等于自动对焦已完成。尚未向未知地址发送马达命令，
也未执行全行程扫焦或 OTP/校准写入。

## 提取入口

Debian WSL：

```sh
python3 m10-mainline/tools/extract_stock_camera.py
python3 m10-mainline/tools/analyze_stock_camera.py
```

主要原文件：

- `etc/cam_board.xml`
- `etc/IMX258_GEIR180235_OTP.xml`
- `etc/IMX258_GEIR180236_OTP.xml`
- `etc/IMX258.xml`
- `etc/GC2375.xml`
- `lib{,64}/hw/libisp_isi_drv_IMX258.so`
- `lib{,64}/hw/libisp_isi_drv_GC2375.so`
- `lib{,64}/hw/camera.rk30board.so`
- `lib{,64}/lib_rkisp1_api.so`

用于对照的 libcamera v0.8.0 算法源码在
`upstream/libcamera-camera-reference/`，来源记录见其 `manifest.json`。
