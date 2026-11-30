# Mobian GPS 使用及移植状态

更新：2026-11-28。GPS 已在当前平板及本地完整刷机镜像启用，并已整合 GeoClue 与按需供电。

- UART3：`/dev/ttyS3`，9600 8N1，设备树已启用并固定串口别名。
- 电源：GPIO4_D5，由 `m10-gps-power.service` 控制，不是常开 GPIO hog。
- gpsd：读 `/dev/ttyS3`，配置 `-b -n -s 9600`，不发送接收器配置命令；默认不随开机直接拉起，改为由 `gpsd.socket` 与 `gpsd-geoclue-bridge.socket` 按需唤醒。
- GeoClue 对接：通过 `/etc/geoclue/conf.d/50-m10-nmea.conf` 启用 `[network-nmea]` 并指向 `/run/gps-nmea.sock`；仅当应用请求高精度（`EXACT`）定位时 GeoClue 才连接该 Socket 并拉起 `gpsd.service`（含供电与辅助注入）。
- 按需断电与上次位置缓存：当所有地图/GeoClue 高精度客户端或 `cgps` 等 `gpsd` 客户端退出后，`m10-gnss-power-ctl` 与 `gpsd-idle-ctl.service`（`/usr/libexec/m10-gnss-idle-watch`）会在缓冲等待后缓存最近有效坐标至 `/var/lib/gpsd/last_fix.json`，并停止 `gpsd.service`（联动关闭 GPIO4_D5 供电），同时保留 `gpsd.socket` 与 `gpsd-geoclue-bridge.socket` 常驻监听（待机零硬件功耗）。
- 公开 rootfs 镜像与源码包中不包含 `/var/lib/gpsd/last_fix.json`；若该文件不存在或超过 3 天，启动前仅执行 UTC 时间辅助注入。
- 使用修好充电拔插的 #10 内核，显示配置未变，原厂 recovery 未修改。

查看与测试 GPS：

```sh
cgps -s
systemctl status gpsd m10-gps-power gpsd.socket gpsd-geoclue-bridge.socket
```

手动强制停止或重启：

```sh
sudo systemctl stop gpsd.service
sudo systemctl start gpsd.service
```

## 本地镜像与源码

- `artifacts/mobian-m10-boot.img`：已统一更新为 GPS 设备树 + 充电修复内核。
- `artifacts/mobian-m10-rootfs.img.gz`：已安装 `gpsd`、`gpsd-clients`、`geoclue-2.0`，包含电源程序、GeoClue NMEA Socket 桥接、按需断电服务与开机按需 Socket 配置。
- `artifacts/install-manifest.json`：镜像配对和 SHA256 信息。
- `../packages/gps/`：按白名单导出的 GPS 集成源码、配置、构建脚本、许可证和验证摘要。
- `artifacts/m10-mobian-gps-source-20261128.tar.gz`：同一份源码包。

公开脚本已实测重建电源程序、GPS DTB 和 boot，与平板版本逐字节一致。
源码包不包含密码、SSH 主机私钥、Wi-Fi 配置、原厂镜像或坐标轨迹/位置缓存。
它是 GPS 集成源码包，不代表整个 M10 内核移植的完整对应源码发行；
分发完整内核/固件镜像前，还需整理完整内核对应源码、全部补丁及固件许可。
未自动发布到任何网站。

## 阳台测试结果与边界

第一轮 5 分钟：1839 条有效 NMEA，0 条坏帧，无定位。
电源服务停启验证后第二轮 10 分钟：3689 条有效 NMEA，0 条坏帧，无定位。
随后 150 秒补充采样收到 905 条有效 NMEA、0 条坏帧；原始 GSV 报告从单组最多 2 颗增加到最多 7 颗，但仍无参与定位卫星和有效位置。
注意 gpsd 此时没有给出相应 SKY 统计，不能把 JSON 默认的 0 当作原始 GSV 的完整结论。
报文类型包括 RMC/GGA/GSA/GSV，gpsd 正确识别为 NMEA0183、9600 8N1。

**2026-11-28 后续已获得并验证 3D 定位（1 m 精度），以上早期未定位记录作为历史测试保留。**
室外首次冷启动通常需要 1～3 分钟；若长期无法定位，再核对天线、射频供电或原厂初始化流程。
目前未猜测芯片配置命令，也未清除接收器的非易失配置。

测试只保存报文计数、状态、卫星数量和是否出现过坐标字段，不保存实际坐标或轨迹。
深睡恢复仍在后续计划中。

证据位于 `analysis/gps-balcony-*.json`、`analysis/gps-power-cycle.txt`、
`analysis/gps-public-rebuild-check.txt` 与 `analysis/gps-offline-final-audit.json`。

## 时间辅助、粗略位置缓存及最终定位确认

已从原厂 HAL 还原时间与粗略位置帧，新实现通过六组原厂仿真参考向量。
时间帧实机收到接收器 ACK；当前默认在 `gpsd` 启动前、NTP 已同步时进行一次时间辅助，
若设备本地 `/var/lib/gpsd/last_fix.json` 存在且在 3 天内更新过，则一并传入 `--coarse-config` 做粗略位置辅助；
未同步或辅助失败会跳过，不影响普通 `gpsd`。本轮不继续完整 SUPL/网络星历客户端。

后续 30 秒实测：3D 定位、最多 15 颗可见/6 颗参与，271 条有效 NMEA、0 坏帧。
已实测验证 GeoClue `/run/gps-nmea.sock` 与 `gpsd.socket` 两条路径均可按需拉起硬件并获得 1m 精度定位，退出后自动停止 `gpsd.service` 与 `m10-gps-power.service`。
LNA/原厂文件路径及报文格式详见 `GNSS-LNA-ASSIST.zh-CN.md`。
本地完整镜像与公开 GPS 源码包已同步更新为相同按需 GeoClue 版本。
