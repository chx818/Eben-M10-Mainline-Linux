# GPS/北斗与 A-GNSS 调查（2026-11-28）

地图应用/GeoClue 整合已按用户要求取消，保留 gpsd 开箱即用。

## 北斗

实机 NMEA 统计有持续的 BDGSV（北斗 GSV）及 GPGSV/GNGSA/GNRMC/GNGGA。
因此接收器至少启用了北斗信息输出，不需要另加“北斗驱动”。
现有观测尚无有效2D/3D位置，不能据 BDGSV 输出证明北斗已参与位置解算；
也不把单组最大7颗卫星认定为7颗北斗卫星，该字段当时未按talker分别统计。

## 原厂 A-GNSS 依据

从本地原厂 system.img 用 debugfs 只读检查 /etc/tdgnss.conf：
PROJECT=TD1030，UART_DRIVER=/dev/ttyS3，UART_BAUD_RATE=9600，
BDPRNADD=200，GNSS_MODE=3，AGPS_SERVER=supl.google.com，AGPS_PORT=7275。
仅此不能确认实物芯片具体型号、GNSS_MODE各枚举含义或A-GPS曾经工作。

原厂 /lib64/hw/gps.default.so 的符号/字符串包括：
- supl_client_assist_thread、handle_supl_client_response
- pack_sdbp_agps、write_agps_data、bd_inject_xtra_data
- td_bdgps_inject_time、td_bdgps_inject_location
- /system/bin/supl-client 及部分厂家协议字符串

说明原厂HAL有SUPL/辅助数据和厂商封包实现线索，不是仅有空配置项。
但原厂 system.img 的 /bin/supl-client 不存在。
HAL依赖Android liblog/libcutils/libhardware/libc++/bionic，不能直接作为Mobian守护进程使用。
没有执行原厂二进制、发送接收器命令或更改波特率/GNSS模式/非易失配置。
原厂HAL摘录仅用于本地调查，文件名 gps-stock-hal.private.so，未加入公开源码包。

## A-GNSS 实施前仍需完成

1. 确认该接收器/固件的厂商协议以及时间、粗略位置、星历辅助数据格式。
2. 选择可工作的SUPL或星历数据来源，核实是否覆盖GPS和北斗以及其服务条件。
3. 在Linux实现SUPL获取与厂商数据转码/串口注入，避免与gpsd抢串口。
4. 对注入响应、断网回退、数据有效期和首次定位时间做实测，再写入默认镜像。

当前 gpsd -b 是禁止向接收器写入，并不是安装gpsd就会自动下载A-GPS数据。
关闭-b也不会自动获得该硬件专用的辅助能力。
目前结论：有支持A-GNSS的强线索且值得适配，但尚未实现、不能承诺已经可用。

外部一手参考：
- gpsd NMEA: https://gpsd.io/NMEA.html
- gpsd readonly: https://gpsd.io/gpsd.html
- 基于TD1030的模块厂商文档: https://docs.longan-labs.cc/1040005/

2026-11-28 后续：按用户最新方向暂停完整SUPL，已实现并实测时间辅助ACK，
粗略位置帧有匹配原厂的实现但未配置/注入实际城市。
随后gpsd实测获得3D定位，最多15颗可见、6颗参与。
先前“尚未实现/没有有效定位”仅适用于早期状态；完整网络星历仍未实现。
详见GNSS-LNA-ASSIST.zh-CN.md。
