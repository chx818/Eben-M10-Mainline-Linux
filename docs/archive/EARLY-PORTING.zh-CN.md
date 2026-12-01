# E人E本 M10（RK3399）主线 Linux / postmarketOS 移植记录

**最新状态请先阅读 [STATUS-pmos.zh-CN.md](STATUS-pmos.zh-CN.md)（Mobian 最新状态见 [../ADAPTATION-TODO.zh-CN.md](../ADAPTATION-TODO.zh-CN.md)）。**
现已完成原厂完整镜像格式的真机验证，并临时将主线诊断镜像写入 recovery 进行首启测试；
未获得主线 USB 启动证据。随后用户拔线正常启动 Android，
已恢复原厂 recovery 并验证六个原厂启动相关分区均与备份一致。
下方保留早期分析与构建说明，其中“未写入”的段落描述此前阶段，不代表当前设备状态。

更新日期：2026-11-25。当前阶段是**主线启动前的适配与恢复准备**。
当前文件不是已经验证可用的 postmarketOS 刷机包，也没有向平板写入新内核。

用户已要求首轮测试前尽量扩大适配范围。目前增加了 `full` 扩展配置：
双 DSI 面板驱动、PWM 背光、Wacom 设备树支持、FT5822 实验性匹配、GPU、
按键、温度与 CPU 调频、耳机音频，以及 Linux 请求 loader 模式的入口。
同时准备本地 postmarketOS edge / Phosh 设备包和 rootfs。
编译和打包状态以 `artifacts/full/verification.json` 与构建日志为准；
所有新增功能均尚未进行真机启动测试。

## 进入真机测试前需要处理什么

ADB root 已成功连接、读取和备份。执行 `adb reboot bootloader` 后，Windows 枚举出
`USB\VID_2207&PID_330C`，设备问题代码 **28：未安装驱动**。没有枚举出 fastboot。
所以先暂停尝试新系统启动。本地适配和构建可以继续，
Rockusb 驱动与实体恢复入口在进入真机测试前处理。

1. 如果仍在下载模式，长按电源约 10–15 秒尝试重启回 Android。
   这是建议操作，按键时长和无 Android 情况下进入下载模式的按键组合还需要真机确认。
2. 安装本目录 `windows/DriverAssitant_v5.14/DriverAssitant_v5.14/DriverInstall.exe`：
   右键“以管理员身份运行”，选择 Install Driver。
   或者在管理员 PowerShell 执行下列脚本，只安装匹配的 x64 Rockusb 驱动：

   ```powershell
   powershell -ExecutionPolicy Bypass -File "m10-mainline\windows\install-rockusb.ps1"
   ```

3. 回到 Android 并保持 USB 调试连接，交由下一轮继续测试。
   也可以在设备仍处于下载模式时安装驱动，然后让下一轮先读回确认。

驱动包从 Radxa 官方下载站获取。`rockusb.inf` 明确包含 `VID_2207&PID_330C`；
x64/win10/rockusb.cat 的本机签名验证结果为 Valid，签名者为
Microsoft Windows Hardware Compatibility Publisher。驱动助手本身未签名；
上面的 PowerShell 脚本直接调用系统 pnputil 安装带有效目录签名的驱动。
驱动和 RKDevTool 只做了下载、解压与签名检查，没有执行安装或刷写。

## 硬件与原厂启动布局

| 项目 | 已取得的证据 |
|---|---|
| 品牌 / 产品型号 | E人E本 / M10，用户确认 |
| 系统展示名称 | E人E本 M10；后续用于设备包名称及桌面“关于设备”信息 |
| 板级 compatible | `rockchip,rk3399-m10`, `rockchip,rk3399` |
| Android | 7.1.2 userdebug，2021-01-30 构建 |
| 原厂内核 | Rockchip 4.4.83 |
| CPU / 内存 | RK3399，4×A53 + 2×A72，约 4GB RAM |
| 存储 | 64GB 级 eMMC |
| 屏幕 | 1536×2048，双 DSI，原厂使用 8 lanes 私有描述 |
| Wacom | I²C3 地址 0x09；原厂识别坐标 11981×15974、压力最大值 4095 |
| 手指触摸 | I²C5 地址 0x38，原厂日志 ID 0x5822，对应 FT5822 系列；10 触点配置 |
| PMIC | RK818，I²C0 地址 0x1c |
| 电池计量 | 原厂同时存在 RK818 电池逻辑和 I²C4 地址 0x55 的 bq27x00 |
| 声音 | RT5651，I²C1 地址 0x1a |
| Wi-Fi/蓝牙 | DT 写有 AP6354，但节点 disabled，原始 SDIO 设备列表为空；不能据此断言实装模块 |
| 原厂 U-Boot | 2014.10-RK3399，2021-01-30 构建 |

产品身份以用户确认的“E人E本 M10”为准。原厂 Android 的
`rockchip` / `rk3399_mid` 是通用厂商配置，不能作为最终系统的产品展示名称。
设备树源码的 `model` 已更新；“关于设备”的显示还需在后续设备包与桌面配置中设置，
不能仅依靠设备树自动生效。已经生成的旧二进制产物需在下次构建时同步更新。

特别注意：

- `boot.img` 是 **KRNL 包装的压缩 ramdisk**，并不包含完整 Android boot header/kernel。
- 内核在 `kernel.img`，设备树在 `resource.img` 的 `rk-kernel.dtb`。
- `recovery.img` 也是 KRNL 包装的 ramdisk。替换 kernel/resource 会同时影响 recovery 启动，
  因此不能把“原厂 recovery 分区没动”当成已经有救援内核。
- `mtdparts` 偏移是原厂转换层地址，以物理 LBA 0x2000 为基准。
  **物理 LBA = parameter 偏移 + 0x2000**，全部 15 个分区已用真机 sysfs 验证。
- 完整分区表见开发记录 `analysis/partition-layout.md`（历史工作区目录，摘要见 [../INSTALL.zh-CN.md](../INSTALL.zh-CN.md)）。
- 原厂是 parameter 分区布局，不要直接把通用 RK3399 整盘 GPT 镜像写到 eMMC 0。

## 移植计划与通过条件

| 阶段 | 工作 | 通过条件 / 当前状态 |
|---|---|---|
| 1 | 原厂镜像分析、设备树与分区识别 | 已完成，含真机交叉核对 |
| 2 | 启动分区备份和镜像格式校验 | 已完成，六个分区与原 dump 一致 |
| 3 | 确认无需可启动 Android 的救援入口 | 进行中：下载模式可枚举，Windows 缺 Rockusb 驱动，物理按键进入方式尚未验证 |
| 4 | 主线内核和 RAM 诊断环境，含扩展硬件配置 | 本地构建；产物状态以 artifacts/full/verification.json 为准 |
| 5 | 首次启动测试 | 待进行；USB 串口/网络出现、uname 显示新内核、能导出 dmesg |
| 6 | 显示、触摸、Wacom | 待进行；屏幕稳定亮起，触摸/笔坐标与压力正确 |
| 7 | 电源、充电、音频、无线、休眠 | 待进行；尤其要先验证充电限流、温度与电量，再考虑长期使用 |
| 8 | postmarketOS edge 设备包和 rootfs | 首轮真机测试前准备本地构建，首启后验证桌面与输入 |
| 9 | 固定安装与回滚演练 | 待前序通过；保留原厂 loader/U-Boot/trust 与 Android 备份 |

postmarketOS 的 pmaports 已拉取，固定记录见 `analysis/source-versions.json`。
当前上游 `linux-postmarketos-rockchip` 为 7.3.1，未找到 M10 专用设备包。
首轮诊断采用 kernel.org 在 2026-11-25 提供的最新稳定主线 **7.3.6**；
同期 mainline 候选版本为 7.4-rc4，首轮暂用稳定版减少额外变量。
这是当前移植基线，之后可以随主线升级。

## 已准备的代码与构建方式

工作文件全部放在 `m10-mainline/`，原始 dump 保留。
Debian WSL 内安装了交叉编译和 dtc 等构建依赖；源码/中间产物位于
`$M10_BUILD_DIR/`，最终产物复制到 `artifacts/`。

```powershell
python .\m10-mainline\tools\inspect_dump.py
python .\m10-mainline\tools\resolve_layout.py
python .\m10-mainline\tools\rockchip_images.py verify-stock .
wsl -d Debian -- sh m10-mainline/tools/build-kernel.sh
wsl -d Debian -- sh m10-mainline/tools/build-initramfs.sh
python .\m10-mainline\tools\rockchip_images.py pack --kernel .\m10-mainline\artifacts\Image --initramfs .\m10-mainline\artifacts\initramfs-diagnostic.cpio.gz --dtb .\m10-mainline\artifacts\rk3399-m10.dtb --output .\m10-mainline\artifacts
```

`kernel/rk3399-m10.dts` 使用主线 SoC 定义，移植了已知内存范围、RK818 约束、
eMMC 与 USB 外设端口。没有直接把原厂整个 DTB 塞给新内核。
原来的最小诊断配置仍保留；扩展配置位于 `kernel/rk3399-m10-full.dts` 和
`kernel/full.config`。扩展配置开启显示、GPU、输入和调频，但充电逻辑和
休眠仍待单独适配，不能把“驱动已经编译”当成功能已经实测可用。

构建扩展配置：

```powershell
wsl -d Debian -- sh m10-mainline/tools/build-full.sh
```

扩展内核位于 `artifacts/full/`。设备包源码位于 `pmos/`；
`tools/stage_pmaports.py` 生成带真实校验和的本地 pmaports 包。
`tools/build-rootfs.py` 在隔离的 Debian WSL 构建目录中打包本地内核并构建 Phosh rootfs，
不会访问或刷写平板。打包时复用与产物逐字节一致的已编译内核，
另保留完整从源码构建的 APKBUILD。

`initramfs/init` 不自动挂载任何内部文件系统。它计划提供 USB ACM 串口和
RNDIS 网络（平板地址 172.16.42.1），并在进入用户空间后 180 秒重启。
这些行为还需要真机启动验证；内核到不了用户空间时，180 秒自动重启也不会执行。
这个 RAM 环境不是 postmarketOS rootfs。

`full` 配置已加入从真机物理分区表生成的 `blkdevparts=` 参数；
后续 rootfs 以 `pmOS_root` 文件系统标签识别，避免依赖原厂私有分区解析器。
`m10-reboot-loader` 是 Linux 下的软件重启命令；它需要运行中的内核支持，
不会解决内核早期卡死时的恢复问题。

启动分区格式工具已通过 boot/kernel/recovery 三个原始镜像的 CRC 校验，
重新打包后的有效内容与原镜像逐字节一致。新镜像也检查了分区容量上限。
这些检查证明的是格式与大小，不能代替真机启动验证。

## 接下来怎样做启动测试

当前**不执行刷写**。先完成以下具体准备：

1. Rockusb 驱动安装成功，下载接口可以读回扇区。
2. 读回 parameter、U-Boot 等已知内容，对比现有备份，确认工具的地址空间。
   不能因为 Android 物理分区表已确认，就跳过对 Rockusb 工具地址的核对。
3. 测试在 Android 无法启动时，通过实体按键进入下载模式的方法。
4. 从下载模式实际恢复一次原始小分区或做等价恢复演练，再决定首次改写方案。
   若没有可靠恢复方式，改用串口/临时引导等方式继续。
5. 优先检查原厂是否有可用的 fastboot RAM 启动路径；当前
   `adb reboot bootloader` 实际进入的是 Rockusb，不能照搬 `fastboot boot`。

需要写入首次诊断镜像时，计划使用原厂 loader/U-Boot/trust，分别替换：

| 新产物 | 原厂分区 | Android 中已验证的分区设备 |
|---|---|---|
| `kernel-mainline.img` | kernel | `/dev/block/mmcblk0p5` |
| `boot-diagnostic.img` | boot | `/dev/block/mmcblk0p6` |
| `resource-mainline.img` | resource | `/dev/block/mmcblk0p4` |

这些是**配套的三个镜像**。不能把 `boot-diagnostic.img` 单独当成普通完整 Android boot.img。
写入前还需审核旧 U-Boot 对新 DTB 的修改与显示初始化行为；新 DTB 目前只针对内核准备，
原厂 U-Boot 是否接受这份精简设备树仍待验证。

首次测试阶段不需要改 system/userdata，也不需要更换启动加载器。
后续安装 postmarketOS 时，再选择外置存储或专用 rootfs 分区。
如果考虑使用 3GiB system 分区，先核对原 system.img 的完整性和恢复方法；
pmbootstrap 生成的整盘镜像不能直接写入单个 system 分区，必须导出正确的文件系统镜像。
只有主线首启、显示/输入、供电与 rootfs 测试通过，才能提供最终固定安装命令。

## 如何恢复原厂

目前没有写过启动分区，不需要恢复分区；短暂进入下载模式后返回 Android 即可。

后续若测试镜像已写入，应使用**已经验证可用的 Rockusb 下载通道**，
把本次备份里的 `resource.img`、`kernel.img`、`boot.img` 恢复到同名分区，
读回核对 SHA-256 后再重启。因为新 DTB/kernel 会影响 recovery，不能依赖 Android recovery
来救援这三个分区。具体 RKDevTool 配置/地址将在驱动安装并完成读回验证后给出。

如果 Android 仍能正常进入，原厂 `by-name` 路径是：
`/dev/block/platform/fe330000.sdhci/by-name/`。
恢复时按分区名写，不把 parameter 地址直接用作整盘 dd seek。

## 备份与核验资料

- `live/20261125-173832/`：本次从真机重新读取的启动分区、32MiB 前部存储与硬件信息。
- `live/20261125-173832/collection.json`：每项大小与 SHA-256。
- `analysis/stock-dt.json`：原厂运行设备树完整属性。
- `analysis/stock-resource/`：从 resource.img 解出的 DTB 和原厂图片。
- `analysis/physical-partitions.json`：真机物理地址，与 parameter 地址分别保存。
- `analysis/blkdevparts.txt`：未来主线需要的物理分区描述；原厂私有解析器不能直接沿用。
- `analysis/bootloader-probe-*.txt`：本次只查询接口的探测日志。
- `artifacts/full/verification.json`：扩展配置本地产物验证结果，包含未完成事项。

上述是启动恢复备份，不包含 userdata 的完整备份，也不等同于整盘备份。

## 上游来源

```text
Linux releases: https://www.kernel.org/releases.json
Linux source: https://cdn.kernel.org/pub/linux/kernel/v7.x/linux-7.3.6.tar.xz
Linux checksum: https://cdn.kernel.org/pub/linux/kernel/v7.x/sha256sums.asc
postmarketOS pmaports: https://gitlab.postmarketos.org/postmarketOS/pmaports.git
postmarketOS pmbootstrap: https://gitlab.postmarketos.org/postmarketOS/pmbootstrap.git
Rockchip U-Boot reference (not necessarily this tablet's exact revision):
https://github.com/rockchip-linux/u-boot
Driver and RKDevTool: https://dl.radxa.com/rock/tools/windows/
Driver instructions: https://docs.radxa.com/en/som/cm/cm4/low-dev/rkdevtool_use
```
