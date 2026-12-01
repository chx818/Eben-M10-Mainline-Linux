# 仓库与发布物

本项目的交付分成三部分，避免把大镜像、厂商材料和开发日志混进 Git。

## 1. Git 仓库（`release/`）

只提交可审查、可重建的源码和小体积构建输入：

- `README.md`、`LICENSE`、`LICENSES/`、`THIRD-PARTY.md`、`SECURITY.md`、
  `CONTRIBUTING.md`；
- `docs/`：移植记录、安装/发布/打包说明；
- `kernel/`：DTS、板级驱动、补丁、内核配置；
- `drivers/aic8800/`：AIC8800D80 USB Wi-Fi/蓝牙驱动源码（GPL-2.0）与
  对应固件（约 7.5 MB，含通用与 8800D80 两套固件）；
- `overlay/`、`initramfs/`：Mobian 用户空间和首启守护；
- `scripts/`、`tools/`：构建、打包、刷写、设备工具；
- `packages/`：可独立分发的 GPS/storage 源码包；
- `pmos/`：postmarketOS 设备包/内核包源码；
- `firmware/rt2870.bin`：外接 USB 网卡固件（小体积、可再分发）；
- `tests/`：GNSS 参考向量；
- `docs/evidence/`：小型构建/验证清单（参考记录）；
- `dist/README.md`：说明镜像怎么构建、从哪里下载。

`initramfs/busybox` 是构建 boot 镜像所需的静态 aarch64 BusyBox 二进制，
作为受 GPL-2.0 约束的构建输入随仓库提供；对应源码链接见
`THIRD-PARTY.md`。

## 2. Release 附件（`release-assets/publish/`）

上传到 GitHub Releases，不提交到 Git：

| 附件 | 说明 |
|---|---|
| `mobian/mobian-m10-boot.img`（及 `.gz`） | Mobian boot 镜像 |
| `mobian/mobian-m10-rootfs.img.gz` | Mobian 根文件系统（重建后） |
| `manifests/boot-manifest.json`、`rootfs-manifest.json` | 配对清单 |
| `SHA256SUMS` | 平铺文件名的全局校验（可直接配合 GitHub Releases 下载目录校验） |
| `kernel/Image`、`Image.legacy-entry`、`*.dtb`、`config-*` | 可选内核构建产物 |

当前 `release-assets/` 的实际状态：

- `publish/`：只保留本次完整重建、配对一致的 Mobian boot、rootfs、内核产物、清单和 `SHA256SUMS`；
- `mobian/mobian-m10-rootfs.img.gz`：按当前源码重建的 Mobian rootfs（默认用户 `m10` / `mobian`、桌面就绪自动确认、内置外放功放模块与 AIC8800 USB 网卡驱动）；
- pmOS 的 `pmos/` 配方保留在源码仓库中，待完整重打包脱敏后再随 Release 分发。

## 3. 不上传

以下内容既不进 Git，也不进 Release：

- 原厂 `system.img`、`boot.img`、`recovery.img`、`uboot.img`、`trust.img`、
  `resource.img`、`kernel.img`、`system_firmware/`、`extra/`；
- `_private/`：LLM 会话、凭据、设备日志、原厂镜像；
- 含 MAC/BSSID、序列号、位置、账号口令的日志；
- `analysis/`、`live/`、`artifacts/` 中的开发证据和构建缓存；
- `initial-password.txt`、`.env`、`secrets.env`。

## 检查命令

```sh
python3 tools/check_release.py
python3 tools/test_gnss_assist.py
```

维护者的上传步骤见 [RELEASE.md](RELEASE.md)；`release-assets/` 的清单和
校验见其 `README.md`。
