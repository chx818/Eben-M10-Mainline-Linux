# 参考构建/验证记录

这些 JSON 来自 2026-11-25 ～ 2026-11-30 的开发工作区，保留用于追溯当时
的镜像组成和实机验证状态。它们**不是**当前源码树的构建输出。

- `install-manifest.json` — Mobian 交付镜像（boot/rootfs）的哈希与选项。
- `boot-manifest.json` — 交付 boot 的内核/DTB/ramdisk、GPS、分区信息。
- `root-build.json` — rootfs 构建记录。
- `kernel-selection.json` — 当时选择的 kernel artifact。
- `official-image.json` — 官方 Mobian 源镜像的 SHA256/GPG 签名者。
- `filesystem-tests.json` — 设备端文件系统挂载测试结果。
- `mobian-validation.json` — Mobian 首启验证。
- `results-cpuidle.json` / `results-combined.json` — cpuidle/组合内核实验数据。
- `pmos-install-manifest.json` — 早期 postmarketOS 交付镜像的哈希/分区记录。

这些文件可能提到 `artifacts/`、`analysis/` 下的开发机路径；对应的大文件
和原始日志不随源码仓库发布。

> `install-manifest.json` / `boot-manifest.json` 里的
> `position_fix_verified: false` 是 2026-11-29 交付镜像的历史字段。
> 后续 GPS 已完成室外 3D 定位（1 m 精度）与按需供电验收，当前状态以
> `docs/GPS-MOBIAN.zh-CN.md` 和 `docs/ADAPTATION-TODO.zh-CN.md` 为准。
