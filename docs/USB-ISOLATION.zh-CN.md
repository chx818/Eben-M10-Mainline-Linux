# USB 独立测试与自动恢复记录

## 2026-11-26 15:14 受控停心跳重连验证通过

修正版原子发布心跳后，桌面持续通信并完成8MiB RAM传输/哈希校验，
主机关闭SSH并停发心跳60秒。平板日志记录
`M10_USB_LINK_FAILURE uptime=356 state=configured attempts=0`，
随后`M10_USB_RECOVERY_REBIND attempt=1`。
15:12:38重新建立了新的认证SSH并确认配置状态，继续观察至测试结束，
自动返回Android。15:13:56原厂recovery恢复和六分区校验通过。

这证明“心跳失联→一次gadget重新绑定→新SSH恢复”的受控路径可用，
不证明此前Windows设备描述符请求失败的底层原因已修复，
也不覆盖控制器/PHY或内核完全失去响应的情况。
证据：`analysis/usb-rebind2-20261126-1507/`，
含设备侧重连日志、主机事件和原厂恢复结果。
已更新人工验收包中的RAM监测脚本与冻结哈希。

## 2026-11-26 15:06 续测：心跳文件读写竞态

14:55开始的自动重连注入测试，在约54秒正常心跳后先发生连接异常，
没有执行到150秒后的数据传输/故障注入。平板自行回Android，
15:00:56原厂recovery和六分区校验通过。
保留RAM日志最后为UDC configured/high-speed、父子runtime active，
没有WATCH_END或重连记录，因此不能称这次自动重新绑定通过。

代码复核发现：主机直接截断并更新`/run/m10-usb-heartbeat`，
监测shell在`set -e`下直接`read`，恰逢空文件时会退出并执行normal重启trap。
本地空文件回归验证旧读法退出、新读法继续。
这能解释一种提前回退路径，但缺少本次退出码，尚不能确认就是该事件原因，
更不能据此解释先前所有Windows设备描述符错误。

已改为同目录临时文件+rename原子发布心跳和空闲豁免期限，
读侧容忍空值，EXIT trap额外保留退出码和最后快照。
修正版重新打包并于15:06开始实机复测，结果待追加；
正式r9 USB服务没有加入这些RAM诊断守护逻辑。
证据：`analysis/usb-rebind-20261126-1455/`、
`live/mainline-test-20261126-150035/early-trace.txt`。

## 14:35 最新补充

14:25轮已加入RAM自动登录m10，这次确认了真实Wayland相机预览PLAYING、
逐10秒PID检查、持续两分钟；全程USB通信保持，14:31:49自动返回Android、
原厂recovery和六分区校验通过。证据：
`analysis/usb-camera-20261126-142515/`。

14:34额外的自动重新绑定故障注入测试，在首次Android ADB读取就发现无设备，
未写任何分区；Windows也未列出平板USB实例。
只读PnP扫描因非管理员权限被拒绝，未改驱动或电源策略。
因此自动重新绑定的注入测试仍未执行，不把代码存在当成实机验收。
原厂恢复状态保持有效。人工验收入口见`CAMERA-ACCEPTANCE.zh-CN.md`。

2026-11-26，香港时间。永久 boot/system/userdata 未修改。
每次仅临时替换 recovery，测试返回 Android 后恢复原厂 recovery 并校验六启动分区。

## 13:16–13:22 桌面基线

同一 native #5 内核和 lens DT，不加载 sensor/ISP/DW9714 模块，不启动相机，
保留已绑定的 ACM/RNDIS gadget。主机约每 3 秒一次 SSH 心跳。

- 约五分钟、97 次成功的连接状态采样，无连接异常。
- 8MiB RAM 文件传输，SHA-256 精确一致。
- DWC3 环形 trace 开启；采样时 UDC configured、high-speed、carrier=1。
- DWC3 子设备 runtime PM 为 on；父设备为 auto，采样始终 active。
- 没有触发自动重新绑定；自动 normal 返回 Android 成功。
- 13:22:28 原厂 recovery 恢复、六启动分区校验通过。
- reserved pmsg 页日志成功保留到 Android，包含 WATCH_END 与 attempts=0。

证据：`analysis/usb-isolation-gui/`；
`live/mainline-test-20261126-132209/early-trace.txt`。

## 13:26 Android ADB 暂时消失

下一轮刷写脚本在第一个身份读取处发现无 ADB 设备，未发生分区写入。
Windows 也未列出平板实例，不能归为 Linux 相机故障。
13:28 用户拔插后恢复；经过三次 Android 完整开机读取后开始第二轮。
没有证据确认它是主机电源管理、线材/接头、平板 PHY 或其他原因。

## 13:32–13:38 空闲、传输与相机

增加 60 秒无主动主机 USB 流量的间隔，保持 gadget 与角色不变；
间隔结束后 SSH 恢复，8MiB RAM 传输 SHA-256 校验通过。
随后才加载后摄与受限镜头模块。

- 两个模式、每模式三组各 90 帧元数据采集通过。
- 五档镜头控制与聚合梯度/亮度采样通过，未保留图像。
- 尝试运行两分钟 Wayland 预览，但完整日志复核发现进程早已退出：
  `Failed to set pipeline to PAUSED`，当时没有 m10 用户的 Wayland 桌面会话。
  旧结束命令被后面的 `cat` 返回值掩盖，已修正测试为持续检查进程和 PLAYING。
  因此本轮只验证无界面采集/镜头采样，不能计为 GUI 预览通过。
- 全程 USB 心跳没有连接异常，也没有触发自动重新绑定。
- 自动返回 Android，13:38:27 原厂 recovery 恢复及六启动分区校验通过。

证据：`analysis/usb-camera-20261126-133228/`；
`live/mainline-test-20261126-133806/`。

两次未复现不表示 USB 已修好。此次开启 DWC3 trace、持续心跳、自动重连监测，
与此前故障场景存在差异；Android 下也曾掉线。
14:12 的候选曝光/Gamma无界面测试同样未掉线，但预览也没有通过；
下一轮加入只存在于 RAM 副本的 m10 自动登录，验证真正的桌面会话。
目前继续保留 USB 失联恢复机制，不能宣布确定根因或永久修复。

## 自动回退

`manual-gui-usb-watch.sh` 只在 RAM loop 根、实验 DT、活动硬件 watchdog 下运行。
主机心跳失联后最多两次固定 gadget 重新绑定，仍失败或测试结束时 normal 返回 Android；
12 分钟独立测试截止时间和硬件 watchdog 提供额外回退。
Linux 的 USB suspended 状态单独记录，不直接当作描述符读取失败。
短日志定期保存到已保留的 RAM pmsg 页，不写 Android 文件系统。

`restore_after_camera_test.py` 在主机限时一小时等待原厂 Android 4.4.83 完整开机，
随后恢复原厂 recovery 并核对 boot/kernel/resource/recovery/uboot/trust 六个哈希。
实时状态以 `analysis/device-state.json` 和最新恢复结果为准。
