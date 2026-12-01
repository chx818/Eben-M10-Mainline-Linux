# 从私有工作区到公开仓库（维护者清单）

本文说明怎样把当前工作区安全地公开到 GitHub，并发布预编译镜像。
日常刷机/构建请看根 `README.md`；发布附件的整理规则见
[PACKAGING.md](PACKAGING.md) 与 [RELEASE.md](RELEASE.md)。

## 0. 准备

- 一个 GitHub 账号（组织也可以）。
- 本机安装 `git`；可选安装 GitHub CLI `gh`（简化建仓库和上传 Release）。
- 确认公开的目录只有 **`release/`**。工作区里的 `_private/`、`release-assets/`、
  `m10-mainline/`、`m10-mobian/`、`analysis/`、`artifacts/`、`live/` 都不要提交。

建议仓库名：`Eben-M10-Mainline-Linux`；描述：
`Mainline Linux (Mobian/postmarketOS) port for the ErenEben M10 RK3399 tablet`。
建议 topics：`linux`、`rk3399`、`mobian`、`postmarketos`、`arm64`、`tablet`。

## 1. 发布前检查（每次 push 之前）

```sh
cd release
python3 tools/check_release.py
python3 -m py_compile tools/*.py scripts/prepare/*.py
for f in scripts/*.sh flash-mobian.sh; do sh -n "$f" || echo "BAD $f"; done
sh -n initramfs/init
python3 tools/test_gnss_assist.py
```

人工确认：

- 没有把 `_private/`、原厂固件、LLM 会话记录、设备日志复制进 `release/`；
- 没有真实 MAC/BSSID、序列号、位置缓存、账号口令；
- `dist/` 只保留 `README.md`（镜像文件不提交；`.gitignore` 已处理）；
- rootfs 镜像是用当前源码重建的（默认密码 `mobian` + 桌面就绪自动确认，提醒用户登录后用 `passwd` 改密；或私有构建生成随机密码）；
- `release-assets/publish/SHA256SUMS` 校验通过，boot/rootfs 的 `build_id` 一致；
- 许可证：仓库 MIT；内核/驱动 GPL-2.0 文件保留 SPDX；第三方见 `THIRD-PARTY.md`。

> 截图 `docs/images/m10-screen.png` 里的壁纸/图标版权属于各自作者，仅作界面示意；
> 如果不想分发这张图，可以删除并在 README 中换一张中性截图。

## 2. 建仓库并推送

### 方式 A：网页建空仓库 + 命令行推送

在 GitHub 上新建一个 **空** 仓库（不要勾选 README/LICENSE），然后：

```sh
cd release
git init -b main
git config core.autocrlf false
git add .
git commit -m "Initial public snapshot: ErenEben M10 mainline Linux port"
git remote add origin https://github.com/chx818/Eben-M10-Mainline-Linux.git
git push -u origin main
```

### 方式 B：GitHub CLI

```sh
cd release
git init -b main
git add .
git commit -m "Initial public snapshot: ErenEben M10 mainline Linux port"
gh repo create chx818/Eben-M10-Mainline-Linux --public --source=. --remote=origin --push
```

### Windows 提交后的可执行位

Windows 上创建的提交通常把脚本记录成 `100644`。Linux 用户 `./scripts/build-kernel.sh`
会失败（文档已给 `sh scripts/...` 的退路，但最好修好）：

```sh
git ls-files 'scripts/*.sh' 'flash-mobian.sh' 'tools/*.sh' 'packages/*/tools/*.sh' \
  | xargs -d '\n' git update-index --chmod=+x
git commit -m "Mark shell scripts executable"
git push
```

## 3. 打 tag 与创建 Release

```sh
cd release
git tag -a v0.1.0-20261201 -m "M10 Mobian WIP snapshot 2026-12-01"
git push origin v0.1.0-20261201
```

上传 `release-assets/publish/` 里的附件（不要提交进 Git）：

```sh
gh release create v0.1.0-20261201 \
  ../release-assets/publish/mobian-m10-boot.img \
  ../release-assets/publish/mobian-m10-boot.img.gz \
  ../release-assets/publish/mobian-m10-rootfs.img.gz \
  ../release-assets/publish/boot-manifest.json \
  ../release-assets/publish/rootfs-manifest.json \
  ../release-assets/publish/SHA256SUMS \
  --title "ErenEben M10 Linux v0.1.0 (2026-12-01)" \
  --notes-file docs/RELEASE-NOTES-v0.1.0.md
```

也可以按 [RELEASE.md](RELEASE.md) 在网页上手动上传；可选附件（`Image`、
`Image.legacy-entry`、`rk3399-m10-mobian-gps.dtb`、`config-7.3.6-m10`）用于核对构建。

## 4. 发布后

1. 确认根 `README.md` 里的 `https://github.com/chx818/Eben-M10-Mainline-Linux/releases` 地址可用。
2. 下载一次 Release 附件，按 README 的 `sha256sum -c` 校验。
3. 如果发现镜像带口令、位置缓存或厂商材料，立即撤回 Release 并重新构建。
4. 更新 `docs/RELEASE-NOTES-*.md` 记录内核 commit、`build_id`、boot/rootfs SHA256。

## 5. GPL 合规

- 内核源码、板级补丁与配置：本仓库 `kernel/`、`scripts/prepare/`；
  发布内核二进制/boot 镜像时，在 Release notes 中给出对应源码 commit/tag；
- AIC8800 驱动：`drivers/aic8800/`（GPL-2.0，含 LICENSE 与上游链接）；
- BusyBox、Ralink 固件等第三方：见 `THIRD-PARTY.md`；
- 原厂 Android 镜像、U-Boot/trust/recovery 不在本仓库分发。

## 6. 绝对不要上传

- `_private/`、`release-assets/`（附件单独上传）、原厂 `system.img` 等；
- 含 MAC/BSSID、序列号、位置、账号口令的日志；
- 构建机路径、构建日志、`initial-password.txt`；
- 未经确认的第三方厂商材料或受版权保护的截图/壁纸（如选择保留 README 截图，
  请自行确认可接受性）。
