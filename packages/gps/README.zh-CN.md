# E人E本 M10：Mobian GPS 源码包

本包只包含 GPS 集成源码、相关板级设备树依赖、配置和构建入口。
它不是完整的主线内核移植源码发行，也不是可直接刷入的固件。
在已有能正常启动、显示及充电的 M10 板级内核上增加 GPS 支持；不适用于其他 RK3399 平板。

## 已知接线

- UART3：`/dev/ttyS3`，9600 8N1。
- RX/TX：GPIO3_B6/B7；保留原厂 UART3 CTS/RTS 引脚配置。
- 电源使能：GPIO4_D5，高有效。
- 原厂 HAL 指向 TD1030，但芯片身份尚未通过查询命令确认，设备树不猜 GNSS compatible。

UART3 在设备树中启用并固定 serial3 别名。
电源不使用常开 GPIO hog；`m10-gps-power` 通过 GPIO v2 字符设备 API 持有该输出，
gpsd 启动前上电，正常停止时拉低并释放。
默认禁用 `gpsd.service` 开机自启，启用 `gpsd.socket` 与 `gpsd-geoclue-bridge.socket`，实现待机零功耗、地图/GeoClue 高精度请求或 `cgps` 访问时按需拉起、用完自动断电。

## 构建与整合

Debian/Ubuntu 构建机需要 make、device-tree-compiler、gcc-aarch64-linux-gnu，
以及已配置好的、可工作的 M10 内核源码及输出目录。

```sh
export KERNEL_SRC=/path/to/linux-with-m10-support
export KERNEL_OUT=/path/to/m10-kernel-output
sh packages/gps/tools/build-gps-public.sh
```

输出 GPS DTB 和静态 power helper，不刷写设备。
板级显示、电源、看门狗等既有内核适配仍须保留，本包不替代这些内核实现。
将新 DTB 合入原 M10 Android boot/RSCE 格式镜像，保留匹配的内核和 initramfs；
不要把 DTB 单独写入 boot，不要刷完整通用 Rockchip 整盘镜像。

在目标 Mobian 根文件系统里安装 `gpsd`、`gpsd-clients` 与 `geoclue-2.0`。
然后在构建机上挂载根镜像并执行：

```sh
sudo DESTDIR=/path/to/mounted-root GPS_OUT="$PWD/build" sh packages/gps/tools/stage-gps-public.sh
```

调试或按需使用：

```sh
cgps -s
sudo systemctl status gpsd m10-gps-power gpsd.socket gpsd-geoclue-bridge.socket
```

`gpsd` 固定读取 `/dev/ttyS3`，选项为 `-b -n -s 9600`。
`-b` 禁止写入接收器，不发送猜测的芯片配置命令；服务仅监听本机。
ModemManager 忽略该串口，避免竞争。
不把本机 2947 端口开放到局域网。

### GeoClue 与按需供电机制

- `/etc/geoclue/conf.d/50-m10-nmea.conf` 启用 `[network-nmea]` 并指向 `/run/gps-nmea.sock`（同时附带 `/etc/apparmor.d/local/usr.libexec.geoclue` 规则以兼容开启 AppArmor 的内核）。
- `gpsd-geoclue-bridge.socket` 监听 `/run/gps-nmea.sock`（`0666`、`Accept=yes`），`gpsd-geoclue-bridge@.service` 将 `gpspipe -r` 接入 Socket；GeoClue 仅在应用请求高精度（`EXACT`）定位时才连接该 Socket，后台低精度请求（如城市级时钟/天气）不会误触发硬件上电。
- 退出时由 `m10-gnss-power-ctl` 与 `gpsd-idle-ctl.service`（`m10-gnss-idle-watch`）检查无活跃 GeoClue 桥接实例与 `2947` 端口客户端后，先通过 `m10-gnss-cache-fix` 缓存最近有效坐标到 `/var/lib/gpsd/last_fix.json`（若尚未定位则保留旧缓存），再停止 `gpsd.service` 切断 GPIO4_D5 供电，保持 `gpsd.socket` 与 `gpsd-geoclue-bridge.socket` 监听。

## 验证与已知限制

`tools/observe_gps.py` 通过本机 gpsd 观察 JSON/NMEA，检查 NMEA 校验，
仅记录报文数量、协议、卫星数量、定位模式及是否曾有坐标字段，不保存坐标或轨迹。

```sh
python3 tools/observe_gps.py --seconds 300 --output /tmp/gps-check.json
```

本轮已验证 UART 数据、gpsd 解析、服务供电、3D 定位与 GeoClue / `cgps` 按需唤醒断电。
本机已有的充电拔插修复保留，补丁附在 `kernel/` 中作为来源说明。

## 发布边界与许可

未包含登录凭据、SSH 主机密钥、Wi-Fi 配置、私有原厂镜像、GNSS 轨迹、设备位置缓存 `/var/lib/gpsd/last_fix.json` 及原厂 HAL/固件。
没有自动发布到任何网站。
GPIO helper、按需供电脚本与本包的构建/观察脚本按 MIT 许可提供；设备树按文件内 SPDX（GPL-2.0-only OR MIT）。
附带的 Linux PHY 补丁遵循上游文件 GPL-2.0-or-later。
板级依赖与内核配置用于复现，不能替代完整内核对应源码；分发内核二进制前仍需提供
对应版本完整源码、所有本地补丁及其构建说明。分发含固件的完整系统镜像前也需单独确认固件许可。

## 2026-11-28 时间辅助与按需定位更新

已加入独立实现的 `m10-gnss-assist.py`。`gpsd` 启动前会在 NTP 同步的前提下发送一次
原厂兼容的易失时间辅助帧，并在设备本地 `/var/lib/gpsd/last_fix.json` 存在且未超过 3 天时一并注入粗略位置；
未同步或失败就跳过，不妨碍 `gpsd`。
`gpsd` 本身仍保持 `-b`，接收阶段不写入。辅助操作发生在 `gpsd` 打开串口之前。
这不是完整 SUPL 网络星历 A-GPS，也不代表证明 LNA 达到最佳状态。

协议、十六进制示例、校验与 LNA 调查边界见 `GNSS-LNA-ASSIST.zh-CN.md`。
可在 Linux 运行 `python3 tools/test_gnss_assist.py` 验证六组独立参考向量及边界检查。
