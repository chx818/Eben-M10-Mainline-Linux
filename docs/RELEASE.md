# 发布流程（维护者）

本文面向仓库维护者，不是刷机用户。普通用户只需要从仓库的 **Releases**
页面下载镜像；这里说明镜像怎么生成、检查并上传。

仓库/发布物的完整划分见 [PACKAGING.md](PACKAGING.md)。大镜像不提交到
Git，上传集合放在源码仓库之外的 `release-assets/publish/`。
2026-11-30 已用当前源码重建 rootfs（随机初始口令 + 强制改密 + 锁定 root，
并内置 AIC8800 USB 网卡驱动），旧 `hold-rootfs/` 已删除。

## 1. 生成镜像

在 Debian/WSL 构建机：

```sh
python3 tools/fetch_official.py
./scripts/build-kernel.sh
./scripts/build-boot.sh
M10_PASSWORD='<release-password>' ./scripts/build-rootfs.sh
```

`build-rootfs.sh` 默认会先运行 `scripts/build-aic8800.sh`（内置 AIC8800D80
Wi-Fi/蓝牙驱动），可以用 `M10_ENABLE_AIC8800=0` 关闭。需要外网时代理通过
`http_proxy`/`https_proxy` 环境变量传入。

Windows 上提交的脚本可能缺少可执行位；必要时用 `sh scripts/...` 运行。

`dist/` 中应包含：

```text
mobian-m10-boot.img
mobian-m10-boot.img.gz
mobian-m10-rootfs.img.gz
boot-manifest.json
rootfs-manifest.json
SHA256SUMS.boot
SHA256SUMS.rootfs
Image
Image.legacy-entry
rk3399-m10-mobian-gps.dtb
config-7.3.6-m10
```

boot 和 rootfs 必须来自同一次构建，`build_id` 一致；不要混用不同日期的
boot/rootfs。

## 2. 发布前检查

```sh
python3 tools/check_release.py
python3 tools/test_gnss_assist.py
python3 -m py_compile $(find tools scripts -name '*.py')
sh -n scripts/*.sh initramfs/init
```

还需要人工确认：

- `check_release.py` 无密码、私钥、主机路径、MAC、私有 IP。
- rootfs 没有打包 `/var/lib/gpsd/last_fix.json`、构建日志、`initial-password.txt`。
- 镜像内是随机密码 + `chage -d 0`，不是历史测试口令；`rootfs-manifest.json` 中 `password_forced_change`/`password_authentication` 均为 true。
- 没有把原厂 `system.img`、`boot.img`、`recovery.img`、`system_firmware/`、
  LLM 会话记录或设备日志放进发布附件。
- boot/rootfs 的 `build_id` 一致，`boot-manifest.json` 与
  `rootfs-manifest.json` 的哈希匹配。
- 对应的完整内核源码、配置、补丁和构建说明都在本仓库中（GPL 要求）。

## 3. 版本与标签

建议使用日期或语义化版本：

```text
v0.1.0-20261130
```

打 tag 并推送：

```sh
git tag -a v0.1.0-20261130 -m "M10 Mobian WIP snapshot 2026-11-30"
git push origin v0.1.0-20261130
```

## 4. 创建 Release 并上传

在 GitHub 仓库页面：

1. **Releases → Draft a new release**。
2. 选择上面的 tag，标题写设备/系统/快照，例如
   `M10 Mobian WIP 2026-11-30`。
3. 上传 `release-assets/publish/` 下的附件：
   - `mobian/mobian-m10-boot.img`
   - `mobian/mobian-m10-boot.img.gz`
   - `mobian/mobian-m10-rootfs.img.gz`（重建并移入 publish 后）
   - `manifests/boot-manifest.json`、`manifests/rootfs-manifest.json`
   - `SHA256SUMS`（或 `SHA256SUMS.boot` / `SHA256SUMS.rootfs`）
4. 可选附件：`kernel/Image`、`kernel/Image.legacy-entry`、
   `kernel/rk3399-m10-mobian-gps.dtb`、`kernel/config-7.3.6-m10`
   （便于核对构建，不替代源码）。
5. Release notes 写明：
   - 设备型号和“实验性/WIP”状态；
   - 已验证/未完成功能（参考根 README 的状态表）；
   - 必须备份 boot/recovery/system/userdata；
   - 首次启动 900 秒内确认守护、首次登录改密、自动扩容；
   - 已知问题（相机/内置无线/深睡/电量/U 盘重连）；
   - 安装文档链接（根 README 的“刷入 Mobian”）。
6. 发布后，README 的“下载镜像”段落只需要指向本仓库的 Releases 页面；
   访客 README 不写“上传到维护者服务器”这类发布步骤。

## 5. postmarketOS 附件

pmOS 的 boot/system 镜像属于另一条用户空间，体积约 3 GiB。若发布：

- 单独建一个 Release 或在同一 Release 中加 `pmos-*` 附件；
- 文件名和历史交付保持一致：
  `android-postmarketos-device.img`、`pmos-eben-m10-rootfs.img`；
- 在 `pmos/README.md` 中记录 SHA256；
- 不要把原厂 `system.img` 当作 pmOS 镜像上传。

## 6. 发布后验证

- 下载一次附件，按 README 的 `sha256sum -c` 校验。
- 在一台可恢复的设备上走一遍预检和 `--write`；至少确认 boot 能启动、
  首启守护能确认、SSH 能登录。
- 记录发布当天的内核 commit、`build_id`、boot/rootfs SHA256。
- 如果发现镜像带密码、位置缓存或厂商材料，撤回 Release 并重新构建。

## 7. 不要上传

- 原厂 `system.img`、`boot.img`、`recovery.img`、`uboot.img`、`trust.img`、
  `resource.img`、`system_firmware/`、`extra/`。
- `_private/` 下的任何内容（LLM 会话、设备日志、凭据、原厂镜像）。
- 含 MAC/BSSID、序列号、位置、账号口令的日志。
- 构建机的 `initial-password.txt` 或 `.env`/`secrets.env`。
