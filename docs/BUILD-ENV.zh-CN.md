# M10 编译环境现状与重建步骤

> 2026-11-30 整理说明：本文保留开发时的环境记录，路径中的
> `m10-mainline/`、`m10-mobian/` 是旧工作目录。当前源码树的构建入口
> 是 `scripts/build-kernel.sh` / `scripts/build-boot.sh` /
> `scripts/build-rootfs.sh`；下文可用于排查依赖缺项，但具体路径以
> 根 README 为准。

2026-11-29。本文件记录一次接手检查的结论：**原先用于构建内核和 rootfs 的 WSL 目录已经不存在**，
以及在不重装发行版的前提下如何把它重建回来。当前已交付的镜像是完整的，重建环境只影响“下一次改内核”。


## 0. 2026-11-29 恢复记录（已可编译）

用户提供了 WSL root 权限，环境已按本文档第 3 节重建完成：

- Debian WSL 内已装：`build-essential bc bison flex libssl-dev libelf-dev dwarves
  device-tree-compiler gcc-aarch64-linux-gnu binutils-aarch64-linux-gnu
  qemu-user-static rsync python3-paramiko u-boot-tools git`
  （gcc 14.2.0、dtc 1.7.2、pahole 1.30、rsync 3.5.0）；
- 源码树：`$M10_BUILD_DIR/linux-7.3.6`（1.8 GB，从
  `m10-mainline/upstream/linux-7.3.6.tar.xz` 解包）；
- 已执行 `scripts/prepare/prepare_kernel.py`，并回填 `rk3399-m10*.dts*` 与
  `rk3399-m10-mobian-gps.dts`（后者原文件是 CRLF，拷贝时已转 LF）以及 Makefile 条目；
- 输出目录：`$M10_BUILD_DIR/out-wifi-candidate`，
  配置以 `artifacts/boot-gps/config` 为基线 + `kernel/daily-storage.config` 片段；
- **编译验证通过**：`make -j6 Image modules` → `Image` 22,722,568 B、
  `kernel.release = 7.3.6-m10`、20 个 `.ko`、0 error / 0 warning。

与交付 `#14` 的已知差异（两处旧实验补丁未在 `prepare_kernel.py` 里）：
`CONFIG_EBEN_M10_BOOT_FALLBACK`（`kernel/m10-boot-fallback.c`）与
`CONFIG_M10_EARLY_TRACE`（`kernel/m10-early-trace.patch`）。做“逐字节复刻 #14”时需要补上这两项。

`m10-mobian-build`（rootfs 组装树：`root/`、`rootfs.img`）仍未重建；只重编内核不需要它。

另外 2026-11-29 清理了 C 盘：`%TEMP%\Cheat Engine` 下 115 GB 临时文件 +
陈旧 temp + 回收站，C: 可用空间 85.3 → 204 GB。

## 1. 检查结论（2026-11-29）

**原因已确认**：整个项目是从另一台电脑搬过来的，本机 Debian WSL 从未部署过这套构建环境。
原机上的 `~/m10-mainline-build` 等目录没有随项目一起拷过来，本机也没有它们的历史副本。
下面的检查是“本机到底缺什么”的证据，不是误删事故。

| 项目 | 结果 |
|---|---|
| 已注册的 WSL 发行版 | 仅 `Debian`（WSL2），VHDX `ext4.vhdx` 16.63GiB，内部已用约 13GiB |
| `~/m10-mainline-build`（内核源码 + `out-wifi-candidate`） | **不存在** |
| `~/m10-mobian-build`（`root/`、`rootfs.img`、`legacy-*` 组装目录） | **不存在** |
| `linux-7.3.6` 源码树 | **不存在**（`find / -xdev -name 'linux-7.3.6*'` 无结果） |
| 交叉工具链 | `gcc-aarch64-linux-gnu`、`binutils-aarch64-linux-gnu` 均未安装 |
| 内核构建依赖 | `bc`、`bison`、`flex`、`libssl-dev`、`libelf-dev`、`dwarves`、`device-tree-compiler` 均未安装 |
| 镜像打包依赖 | `qemu-user-static` 未安装；`python3-paramiko` 未安装（实机脚本用） |
| root 权限 | `sudo -n true` 失败：`sudo: a password is required`，非交互会话无法安装软件包 |
| 网络 | 可用（经本机 TUN 代理访问 deb.debian.org 返回 200） |
| 项目源码与交付物 | **完好**：内核源码 tarball、DTS/驱动/patch、配置片段、已构建的 Image/模块/boot/rootfs 都在 `m10_dump` 内 |

结论：**把现有镜像刷进平板再做验收，不受影响**；但任何需要重新编译内核或重打包 rootfs 的工作，
必须先按第 3 节恢复构建环境（需要一次 root 安装 + 一次完整编译）。

## 2. 当前交付物不依赖构建环境

`m10-mobian/artifacts/` 下的安装包可以在任意一台装了 Python 的机器上直接刷写：

- `mobian-m10-boot.img`（24,641,536 B，SHA256 `4a50df95…65453b81`）
- `mobian-m10-rootfs.img.gz`（1,800,206,507 B，SHA256 `79a9bf61…a0ae12b0`）
- 校验值以 `artifacts/install-manifest.json` 为准；2026-11-29 已重新逐字节核对通过。
- 内核侧完整原料保存在 `artifacts/boot-daily-storage-v3/`：`Image`、`config`、`Module.symvers`、
  `modules.tar.gz`、`rk3399-m10-mobian-gps.dtb`、`mobian-daily-storage-boot.img`。
  即使源码树丢失，这些产物也足以回退、对比或替换现有内核。

## 3. 重建步骤（需 root，未在本机执行）

### 3.1 安装依赖

```bash
sudo apt-get update
sudo apt-get install -y --no-install-recommends \
  build-essential bc bison flex libssl-dev libelf-dev dwarves \
  device-tree-compiler gcc-aarch64-linux-gnu binutils-aarch64-linux-gnu \
  qemu-user-static rsync python3 python3-paramiko fdtget u-boot-tools
```

`dwarves` 提供 `pahole`；本机内核开启 BTF，缺失它会在 `modules` 阶段报 `BTF: .BTF.ext` 一类错误。
`qemu-user-static` 只在重新生成 rootfs 与 initramfs 时需要。

### 3.2 还原内核源码树

```bash
export WS=$M10_WORKSPACE
mkdir -p ~/m10-mainline-build && cd ~/m10-mainline-build
tar -xf "$WS/m10-mainline/upstream/linux-7.3.6.tar.xz"          # 得到 linux-7.3.6/
python3 "$WS/m10-mainline/scripts/prepare/prepare_kernel.py" "$PWD/linux-7.3.6"
```

`prepare_kernel.py` 会写入面板驱动、FT5822 触摸匹配、Wacom 改造、RK818 充电保留、看门狗回退标记和
RK818 只读监视驱动，并顺带重新生成 `m10-mainline/kernel/*.patch`。它是幂等的，可以重复执行。

### 3.3 放回板级设备树

```bash
DTS=~/m10-mainline-build/linux-7.3.6/arch/arm64/boot/dts/rockchip
cp "$WS"/m10-mainline/kernel/rk3399-m10*.dts* "$DTS"/
cp "$WS"/m10-mobian/kernel/rk3399-m10-mobian-gps.dts "$DTS"/
grep -q rk3399-m10-full.dtb "$DTS/Makefile" || printf '\ndtb-$(CONFIG_ARCH_ROCKCHIP) += rk3399-m10-full.dtb\n' >> "$DTS/Makefile"
grep -q rk3399-m10-integrated.dtb "$DTS/Makefile" || printf '\ndtb-$(CONFIG_ARCH_ROCKCHIP) += rk3399-m10-integrated.dtb\n' >> "$DTS/Makefile"
grep -q rk3399-m10-mobian-gps.dtb "$DTS/Makefile" || printf '\ndtb-$(CONFIG_ARCH_ROCKCHIP) += rk3399-m10-mobian-gps.dtb\n' >> "$DTS/Makefile"
```

### 3.4 还原配置并编译

`artifacts/boot-gps/config` 是已实机验证的 #10 基础配置；#14 只叠加了 `kernel/daily-storage.config`。

```bash
OUT=~/m10-mainline-build/out-wifi-candidate
mkdir -p "$OUT"
cp "$WS/m10-mobian/artifacts/boot-gps/config" "$OUT/.config"
KERNEL_SRC=~/m10-mainline-build/linux-7.3.6 KERNEL_OUT="$OUT" \
  sh "$WS/m10-mobian/tools/apply-daily-storage-config.sh"     # 内含 olddefconfig 与逐项校验
make -C ~/m10-mainline-build/linux-7.3.6 O="$OUT" ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- -j6 Image modules
```

预期：`$OUT/include/config/kernel.release` 为 `7.3.6-m10`；
`$OUT/.config` 与 `artifacts/boot-daily-storage-v3/config` 应无实质差异（可 `diff` 复核）。

### 3.5 重新打包 boot 与模块

组装脚本仍然在，按当时的链条执行即可（均在 WSL 内，`repo` 指向 `m10-mobian`）：

- `tools/build_daily_storage_v3.py`：由基础 Image/config 生成新 Image、配套模块、`modules.tar.gz` 和 boot 镜像；
- `tools/finalize_daily_storage.py --offline`：把本地 rootfs 同步到配套内核；
- `tools/validate_package.py`：离线校验 rootfs 内容并重新压缩、重写 `install-manifest.json`。

重组装需要 `~/m10-mobian-build/root` 与 `rootfs.img`。若这两个目录也要重建，按 `tools/build_rootfs.py`
的流程从官方 Mobian 镜像重新解包（需 root、`qemu-user-static`，以及 `analysis/official-image.json`
记录的原始镜像 SHA256）。**只换内核时不必重建 rootfs 组装树**，可直接用现成的 `Image` 与 `config` 做增量包。

## 4. 已知风险

1. **重建不保证逐字节可复现**：编译器版本、路径、时间戳都会影响产物。可复现的是配置与行为，
   所以任何新内核都必须先在平板上完成一次首启与显示/触摸/无线/充电抽查，不能只看哈希。
2. **模块必须与内核同批编译**：本机内核启用 BTF，`mac80211` 等模块带分片 BTF，
   只替换 `Image` 会重现 2026-11-28 #11 的 `failed to validate module [mac80211] BTF: -22`。
3. **保留旧 boot**：每次换内核前把当前 32MiB boot 备份到 `backups/`，
   回退说明见 `INSTALL.zh-CN.md` 与 `FILESYSTEMS.zh-CN.md`。

## 2026-11-29 内核热更新试跑（perf-batch1）：失败与恢复记录

### 做了什么

在恢复好的构建环境里出了一版实验内核（配置 = 交付 #14 基线 + 以下增量）：

```
CONFIG_CPU_IDLE=y
CONFIG_ARM_PSCI_CPUIDLE=y
CONFIG_VIDEO_ROCKCHIP_VDEC=m        # rkvdec 硬解，新增 4 个模块
```

- `Image` 22,726,664 B（sha256 `03d812fb…43ca310`），`7.3.6-m10`，0 error / 0 warning；
- 用 `pack_boot_update.py` 打包：旧 `Image` 换成新内核 + `legacy-entry` 外壳，
  ramdisk 与 resource(DTB) 与交付包逐字节相同；boot 镜像 24,645,632 B
  （sha256 `2693964c…caad0824`）；
- 产物在 `artifacts/boot-perf-batch1/`（boot.img/.gz、modules.tar.gz、manifest.json），
  WSL 内构建树 `$M10_BUILD_DIR/out-wifi-candidate`。

### 刷写过程（每一步都校验）

1. 刷前读取 boot 分区并双备份：设备侧 `/var/lib/m10-backups/perf-batch1/boot-before.img`
   + 本地 `_handoff/boot-before-perf-batch1.img`，sha256 都是
   `ad466387…ae2fb2ee`（= 交付 boot 镜像补齐到 32 MiB 的哈希）；
2. 上传并校验新 boot（sha256 `2693964c…`），`dd` 写 `/dev/mmcblk0p6`，回读与上传哈希一致；
3. 安装配套模块：`/lib/modules/7.3.6-m10` 先整体移到备份目录，再解开新模块并 `depmod`；
4. 重启后**没有回到系统**，设备落到原厂 recovery（用户手动接上 Micro-USB）。

### 恢复过程（已完成，设备已回到 #14）

- 证据：`journalctl --list-boots` 里在 15:52:25（重启瞬间）和 16:02:20（恢复后启动）
  之间**没有任何启动记录** —— 新内核没有跑到 systemd，属于早期失败（未能进入用户态）；
- recovery 里用 adb + 静态 busybox：把本地 32 MiB `boot-before` 写回
  `/dev/block/mmcblk0p7`（Android by-name `boot`，即主线编号的 `mmcblk0p6`），
  回读 sha256 与备份一致；
- 启动后面板、看门狗、模块目录恢复；随后用 USB RNDIS（172.16.42.1）SSH 进入，
  把 `/var/lib/m10-backups/perf-batch1/modules-before`（21 个模块，含 `extra/` 里的功放模块）
  移回 `/lib/modules/7.3.6-m10`，`depmod` 后 `modprobe rt2800usb`，Wi-Fi 立刻恢复
  （`wlx94445235147f` 重新出现），设备现已同时有 Wi-Fi（$M10_HOST）与 RNDIS 两个入口。

### 教训与下一步（重要）

- 主线编号和 Android recovery 的 by-name 编号**差一位**：
  主线 `mmcblk0p6` = Android `boot`（p7）；主线 `mmcblk0p15` = Android `userdata`（p16）。
  写分区时以"恢复 boot 内容哈希"为准，不要照抄编号。
- 内核热更新前，务必把当前模块目录 `cp -a` 到 rootfs 备份目录，失败时 recovery 挂载 userdata 即可回滚。
- 下一步按最小变量排查这版内核为何早期失败：
  1. **先验证打包/刷写链路**：把已知能启动的 #14 `Image` 用同一个打包器重打一份 boot 刷入，
     能启动则链路无误，问题在配置；
  2. 再二分配置：只加 `rkvdec` 一版、只加 `CPU_IDLE/PSCI` 一版，
     找出是哪一个改动导致早期失败（PSCI/cluster idle 与原厂 2021 trust 的兼容性是首要嫌疑，
     原厂 Android 用的是自己的 `rockchip,pm-rk3399` 私有休眠链路，而不是标准 PSCI idle states）；
  3. 每一版都保留 boot/模块双备份，失败后走 recovery 自动回滚。

### 2026-11-29 17:05 根因确认：缺 `EBEN_M10_BOOT_FALLBACK` 导致所有自编内核“启动失败”

用带“持久化启动日志”的 initramfs（把 `/run/m10-mobian-boot.log` 追加写到 boot 分区尾部）
实测自编 repro14 内核，抓到关键日志：

```
M10_DEBUG_INIT_REACHED
M10 boot-mode interface unavailable or unexpected mode
M10 Mobian startup failed: guard did not start
```

即：**内核本身启动正常**，是 initramfs 里的首启守护 `m10-boot-guard start` 失败
（它需要 `/sys/bus/platform/devices/m10-boot-fallback/mode`，由
`kernel/m10-boot-fallback.c` 提供），失败后守护按设计跳回原厂 recovery。
之前所有自编内核（batch1、repro14）都是这个原因，与 cpuidle/rkvdec 无关。

修复：在源码树里补两个本地特性（`scripts/prepare/prepare_boot_fallback.py`、`scripts/prepare/add_early_trace.py`），
配置恢复 `CONFIG_EBEN_M10_BOOT_FALLBACK=y`、`CONFIG_M10_EARLY_TRACE=y`。
重建的 `guardfix` 变体（Image 22,724,616 B，与交付 #14 大小相同）已实机启动成功：
`m10-boot-fallback/mode = 0x5242c300`，Wi-Fi/RNDIS、看门狗、显示均正常。

变体产物在 `artifacts/kernel-tests/<name>/`（config/Image/modules.tar.gz/boot.img/manifest）。
自动化脚本在 `_handoff`：`wsl_build_variant.sh`、`run_variant.py`、`m10ops.py`、`recovery_restore` 流程。

另一个运维点：recovery 重启后 adbd 可能是 shell 用户，需要先 `adb root`；
从 recovery 回系统必须用 `adb reboot`（busybox reboot 会再次进 recovery）。

## 2026-11-29 20:40 补充：第 6 个必做补丁（RT5651 外放）

第 3 节的重建步骤里，除 `prepare_kernel.py` 外还需要对源码树应用以下本地补丁（缺任何一项
都会在实机上表现为具体故障，见 `KERNEL-TESTS.zh-CN.md` 第 12 节）：

```bash
python3 m10-mainline/scripts/prepare/prepare_boot_fallback.py  ~/m10-mainline-build/linux-7.3.6
python3 m10-mainline/scripts/prepare/add_early_trace.py        ~/m10-mainline-build/linux-7.3.6
python3 m10-mainline/scripts/prepare/prepare_display_swap.py   ~/m10-mainline-build/linux-7.3.6
python3 m10-mainline/scripts/prepare/prepare_rt5651.py         ~/m10-mainline-build/linux-7.3.6
```

（`prepare_kernel.py` 已内置调用 `prepare_iommu.py`；`prepare_rt5651.py` 是 2026-11-29 新增，
恢复 RT5651 `LOUT DIFF` 控件，否则 `m10-audio-defaults` 会在该控件处 `set -e` 退出、外放无声。
配置侧 `CONFIG_EBEN_M10_BOOT_FALLBACK=y`、`CONFIG_M10_EARLY_TRACE=y` 必须与源码补丁同时存在。）

## 2026-11-29 22:10 再次补充：PHY 充电通知补丁（第 7 个必做）

`ash
# 用修复后的 PHY 源码覆盖（等价于 kernel/0001-phy-rockchip-usb2-publish-completed-charger-notification.patch）
cp m10-mobian/kernel/phy-rockchip-inno-usb2-charger.c \
   ~/m10-mainline-build/linux-7.3.6/drivers/phy/rockchip/phy-rockchip-inno-usb2.c
`

缺它时 extcon 不发布 DCP，eben_m10-rk818-monitor 把输入限流停在 450 mA，
墙充功率只有约 2 W（修复后 2 A / ~8–10 W）。

可选性能项（非交付必需）：python3 m10-mainline/scripts/prepare/prepare_a72_1992.py <源码树>
给 A72 集群加回原厂 1992 MHz OPP（1.30 V），实测可稳定跑到 1.992 GHz。

## 外接 AIC8800D80 USB 无线网卡

镜像可选内置 AIC8800D80（Wi-Fi+蓝牙二合一 USB 网卡）的树外驱动。内核配置需要
CONFIG_BT_HCIBTUSB=m（蓝牙走标准 btusb）；驱动/固件选择见
[AIC8800.zh-CN.md](AIC8800.zh-CN.md)：M10 上实测的网卡 chip_mcu_id=1，
必须用上游 legacy-mcu1 分支与固件，main 分支的 FMAC 会超出该 MCU 的下载窗口。

构建顺序（uild-rootfs.sh 会自动调用第 2 步）：

`sh
./scripts/build-kernel.sh
./scripts/build-aic8800.sh
M10_PASSWORD='<password>' ./scripts/build-rootfs.sh
`

需要外网（GitHub、Debian/Mobian 镜像）时，通过环境变量传入代理：

`sh
export http_proxy=http://127.0.0.1:7890 https_proxy=
export M10_APT_PROXY=        # 传给 chroot 里的 apt
`

rootfs 构建会安装 eject（用于让网卡从 U 盘模式切到 Wi-Fi 模式）、把模块放进
lib/modules/7.3.6-m10/extra/、固件放进 usr/lib/firmware/aic8800*/，并安装
etc/udev/rules.d/90-aic8800.rules。
