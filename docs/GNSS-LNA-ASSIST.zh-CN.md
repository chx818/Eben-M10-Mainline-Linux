# M10：LNA 排查与辅助定位适配结果

更新：2026-11-28。

## LNA/射频供电

原厂设备树 /wireless-gps 只声明 GPIO4_D5 的 GPS 主电源，以及 UART3 TX 的 GPIO/复用切换。
没有找到独立的 GPS LNA、天线供电或射频开关属性。主线 GPIO4_D5 已为高，
原厂声明常开的 PMIC 供电轨在当前系统也保持开启。
这些软件证据未指出遗漏的 LNA 使能脚，但不能代替实际电压/原理图检查。

原厂 HAL 并非只包含串口路径：它还有针对另一个平台的
/sys/devices/virtual/misc/mtgpio/pin shell 操作，配置 GPIO138 与GPIO18。
它们在这个 RK3399 系统中不存在，不能按同样编号操作 Rockchip GPIO。
HAL 字符串及文件访问检查未找到对应 RK3399 的独立天线/LNA控制路径。
本次没有尝试未知GPIO、改LDO电压、刷GNSS固件或调整射频参数。

## 原厂 A-GPS 线索及本轮范围

原厂 tdgnss.conf：PROJECT=TD1030、GNSS_MODE=3、
AGPS_SERVER=supl.google.com、AGPS_PORT=7275。
不能仅凭这个配置确认具体芯片型号或GNSS_MODE枚举含义。
原厂 HAL 具有 SUPL 客户端调用、辅助星历、时间/位置厂商报文封包逻辑，
但依赖的 /system/bin/supl-client 不在原厂镜像中。

按用户最新方向，本轮收敛为**时间辅助 + 可选粗略位置入口**，
暂停完整SUPL/网络星历实现。未把Android .so部署到Mobian。

## 帧格式

下述字段从原厂封包函数推导，并在PC仿真执行原厂函数获得独立参考输出，
新实现的3组时间+3组粗略位置测试与其逐字节一致。
新代码不依赖或再分发原厂HAL；原厂二进制/反汇编仅留在本地private调查文件。

通用格式：

```
23 3E | class | message | payload_length_u16_LE | payload | CK_A CK_B
```

校验覆盖 class 开始到 payload 末尾，不包含23 3E和校验自身：

```
A = B = 0
for byte in data:
    A = (A + byte) & 255
    B = (B + A) & 255
```

时间辅助 class=04/message=02，payload长度16字节：

| 偏移（payload内） | 字段 |
|---|---|
| 0 | 原厂时间类型标志04 |
| 1..2 | UTC年份 u16 LE |
| 3..7 | 月、日、时、分、秒 u8 |
| 8..11 | 秒内纳秒 u32 LE，匹配原厂gettimeofday的微秒精度 |
| 12..15 | 原厂使用的时间不确定度数值3000000000 u32 LE；具体固件语义未获独立协议手册验证 |

示例：2026-11-28 00:00:00.123456 UTC：

```
23 3E 04 02 10 00 04 EA 07 0B 1C 00 00 00 00 CA 5B 07 00 5E D0 B2 3E 04
```

粗略位置辅助 class=04/message=01，payload长度16：
经度 i32 LE（度*1e7），纬度 i32 LE（度*1e7），原厂零值保留字段 i32 LE，
不确定度 u32 LE（米*100，按原厂单精度浮点计算再截断）。
不能把保留字段零值当作已知海拔；粗略位置不是GPS测得的位置。

**本轮没有给平板注入粗略位置**：没有用户提供的可信位置，不能从NTP推导城市，
也不使用电脑IP或其他隐式来源猜测位置。只提供 --coarse-config 的显式本地入口。
输入必须包含 latitude/longitude/uncertainty_m，数值范围被检查，示例不要当真实位置使用。

## 实机时间注入

平板时间已由NTP同步。停止gpsd、保持/重新启用GPS电源后发送24字节时间帧，
接收器返回校验正确的 class=01/message=01、payload=04 02。
原厂 SDBP_PUB_ACK 函数同样使用01/01并检查payload匹配请求class/message，
因此这是时间辅助命令被接收的ACK，不是仅“串口写入成功”。
ACK不代表获得定位，也不证明缩短首次定位时间。

初版诊断错误地按其他GNSS协议把ACK类设为05/01，随后已核对原厂ACK解析函数修正为01/01；
原始测试报文一直是正确的01/01，服务集成后再次测试已记 receiver_ack=true。

持久化：gpsd的ExecStartPre调用m10-gnss-assist，
在主程序占用串口前尝试一次时间辅助。系统时间未同步或辅助失败时打印原因并跳过，
不阻止普通gpsd启动。gpsd本身仍保持 -b 只读模式。
普通NMEA串口参数在临时操作后恢复，没有竞争读者、永久写配置或循环重置芯片。
默认不请求网络星历、不上传位置。

## 信号采样与结论

当前放置条件未由我们确认是完全无遮挡室外，不能把本轮当成天线硬件合格测试。
第一次60秒采样：GPS最大C/N0约28，非零样本均值约10.24；
北斗最大约30，非零样本均值约21。无定位。
时间辅助后120秒：GPS最大约31、非零样本均值约24.98；北斗最大约23、均值约20.4。
期间有GPS电源/服务重启且卫星集合变化，**不能把差异归因于辅助，更不能证明修好了LNA**。
信号聚合不是“同一时刻4颗稳定高信号”的统计，没有固定阈值保证定位。

下一步是固定位置、无遮挡天空、区分每颗卫星稳定C/N0的观察；
若仍无定位/低信号，再调查天线、LNA实测电压和射频链路。
这不是用户必须立即去执行的测试，本轮没有要求拆机。

相关文件：
- tools/m10-gnss-assist.py（独立实现）
- tools/test_gnss_assist.py 与 analysis/gnss-assist-reference-vectors.json
- analysis/gnss-time-assist-service.txt（实机ACK）
- analysis/gps-lna-regulator-live.txt
- analysis/gps-stock-paths.private.json（不在公开包中）
- overlay/etc/systemd/system/gpsd.service.d/40-m10-time-assist.confonf

## 后续有效定位确认（本轮最终结果）

服务集成后的补充120秒采样出现112条有效RMC，GPS最大C/N0约35，北斗最大约31。
随后独立30秒gpsd采样确认：mode=3（3D）、最多15颗可见、6颗参与定位，
31条有效RMC，GGA质量=1，271条有效NMEA、0坏帧。
已有坐标字段，但未保存或输出其内容。证据：analysis/gnss-assisted-fix.json。

因此当前接收器已完成真实3D解算，不再处于“仅有NMEA、没有定位”的状态。
本次没有同环境反复A/B冷启动测试，不能把成功全部归因于时间注入；
也不能据此认定LNA增益、供电电压或天线匹配均达到最佳。
本轮未发现可确认遗漏的独立LNA软件使能配置。
