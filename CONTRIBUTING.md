# 贡献指南

这是一个硬件相关的实验性移植项目，欢迎 issue 和 PR，但请先理解边界：

- 只支持 Eben M10（RK3399）这一块板；其他 RK3399 平板不能直接套用分区表。
- 内核是 7.3.6 + 板级补丁，不是上游已合并的设备树。
- 改动内核/DTB/overlay 后，旧镜像的“已验证”结论不再成立，需要重新实机
  验收并在 PR 中说明测试条件。

## 报告问题

请附上：

- 硬件版本、原厂 Android 版本、是否保留原厂 recovery。
- 内核 release、boot/rootfs 的 SHA256、构建提交号。
- 复现步骤、期望/实际行为、`dmesg` 中相关片段。
- 脱敏后的日志：删除 MAC、IP、SSID、序列号、位置、账号和密钥。

## 提交 PR

1. 一个 PR 只做一件事；格式化/重排请单独提交。
2. 源码保持可构建：`./scripts/build-kernel.sh`、`./scripts/build-boot.sh`
   至少要在你的环境里跑通；rootfs 改动说明是否实机启动。
3. 新文件加 SPDX 头：
   - 原创脚本/配置：`MIT`
   - 内核/DT/驱动：沿用上游文件许可（通常 `GPL-2.0-only`）
4. 不提交：
   - 原厂 `system.img`、`boot.img`、`recovery.img`、`uboot.img`、`trust.img`、
     `system_firmware/` 等厂商材料；
   - LLM 会话记录、设备日志、`*.db`、SSH 私钥、Wi-Fi 配置、位置缓存；
   - 构建产物（`dist/*.img*`、`*.o`、`*.ko`、`Image`）。
5. 提交前运行：

   ```sh
   python3 -m py_compile $(find tools scripts -name '*.py')
   python3 tools/check_release.py
   python3 tools/test_gnss_assist.py
   sh -n scripts/*.sh initramfs/init
   ```

6. 文档用中文或英文均可；面向国际读者的关键说明建议双语。

## 许可证

提交即表示你同意以本仓库对应文件的许可证发布：原创代码/文档 MIT，
内核派生文件 GPL-2.0（或文件原有 SPDX）。不要引入与 GPL-2.0 不兼容的
代码或厂商闭源二进制。

## 行为

技术讨论对事不对人；不要发布他人的设备标识、位置或聊天记录。
