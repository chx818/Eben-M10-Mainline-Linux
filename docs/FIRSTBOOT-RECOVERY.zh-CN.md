# eMMC 首启回退准备

2026-11-26。本阶段相机按用户要求暂停，先补齐系统启动和恢复基础。

## 18:45 实际eMMC首启与重启已通过

最终r102已写入system/boot并逐块读回一致。
真实eMMC根、图形/USB/SSH、首次确认停狗、正常重启后的不同boot_id、
持久文件和已知构建自动放行均通过。
证据：`analysis/emmc-firstboot-result.json`、
`artifacts/final-r102/emmc-validation.json`。
此前“尚未验证eMMC”的文字保留为历史阶段记录，不再代表本轮最终结论。
首启硬件保护在健康确认后停用，当前未启用系统挂起，不存在默认21秒后误重启策略。
验收后的Micro-USB间歇掉线仍待处理，设备状态与连接状态分开记录。

## 18:32 最终r102与实际安装

用户明确要求停止额外保守循环并转向正式安装。
最终RAM证据为 `analysis/integrated-final-ram-result.json`，
配对构建ID为 `568454d87b672fa37c04203b63c42d57541faf27e3cc4e112f85b9beb548c62e`。
同一组内核、DT、模块与ext4已验证完整PID1、图形进程、USB/SSH、外放功放DAPM，
首次拒绝自动确认、明确确认停狗、已确认构建健康检查自动停狗、真正停喂狗回原厂recovery。
最新guard二进制的45秒截止回退证据为 `analysis/integrated-guard-deadline-result.json`。

镜像冻结于 `artifacts/final-r102/`，并保留r101。
最终启动镜像按既有pack_device_boot方式在RSCE资源区补零至4KiB传输边界，
重算Rockchip头校验并验证拆包；kernel/initramfs/DT内容未变，不因此追加硬件重启。
`build_integrated_install_manifest.py`将配对证据与导出哈希绑定，允许该最终包安装。
不再把“首次实际eMMC启动”当成安装前不可能完成的前提；它是安装后本轮验收。
18:32正在原厂recovery写入system后boot，原厂recovery始终保留。

安装后仍必须验证真实eMMC根、明确确认、正常重启后的不同boot_id和持久文件，
由 `verify_emmc_firstboot.py` 记录。尚未完成前不声明持久启动验收通过。
更早的额外入口拒绝测试止于测试脚本前置误判，未运行新入口也未写boot/system；
用户要求后已停止该边缘实验，不再用它阻塞已通过的保护方案。
移动低功耗仍按 `MOBILE-POWER.zh-CN.md` 单独推进，当前不启用深睡。

## 17:25 整合候选进展

已构建独立 `artifacts/integrated-candidate/`：原生高精度定时器内核、
USB-A、音频MCLK声明、仅电源键的唤醒能力声明，以及受限的易失恢复标记接口。
CONFIG_SUSPEND/CONFIG_CPU_IDLE 本轮仍关闭，避免把深睡问题混入首启测试。

首版守护实测通过错误构建ID/错误PID1根的拒绝、45秒截止进入原厂recovery，
进入recovery后须重新 adb root 才能确认根目录中的恢复程序。
第三轮已确认原厂4.4.83、恢复程序和返回Android后的六启动分区一致。
最早两轮漏了该root步骤，保留为验证脚本失败，不能算完整通过。

完整RAM ext4首轮在测试准备阶段停止：诊断根缺少/etc、上传程序未加执行权限；
没有实际切换到新系统，已经返回Android并核对六分区。该轮不算桌面验证通过。
已修复测试准备，并保留首版产物在 `prototype-a/` 供复核。

后续版本补充：

- 在挂载eMMC根前设置recovery标记并打开有限期watchdog，跨switch_root继续守护。
- 仅允许root确认预期设备、ext4根、板型与配对构建ID；恢复操作仍只写易失寄存器。
- 超时关闭阶段使用有时间上限的子进程执行sync和只读重挂；
  同时覆盖“ext4已挂在/sysroot但尚未switch_root”的失败位置。
- 首次明确确认后，原子写入并同步与构建ID绑定的确认记录，然后核对停狗、清除标记。
- 后续启动仍先开启保护，仅在已有确认记录匹配、图形/本机服务健康时自动确认。
  USB需要正确创建并绑定，不要求每天插电脑才能正常启动。

这些新分支正在实测，**尚未给新候选签发完整首启通过或允许永久刷写的标记**。
现有r9安装门槛保持关闭；新候选目前还是基于r9用户空间的本地overlay，
APK包刷新、完整RAM确认和硬件超时分支通过后才进入安装预检阶段。
实机实时状态仍以 `analysis/device-state.json` 为准。
移动电源/深睡要求见 `MOBILE-POWER.zh-CN.md`。

## 本轮已在实机验证

使用已验证的 native #5 主线内核，启动临时 recovery 和 RAM ext4。
不加载相机/镜头驱动；不挂载 Android 内部文件系统。

1. 在 RAM Linux 中恢复完整原厂 recovery，读回完整 SHA-256 一致。
2. 受限实验模块通过设备树定位 PMUGRF 的 reboot-mode，
   验证地址 `0xff320000 + 0x300`、完整掩码、normal/recovery 魔数。
3. 只把易失启动模式从 `0x5242c300` 改成 `0x5242c303`，读回确认。
   该步骤不写 boot/system/misc 或引导器分区。
4. 关闭原诊断喂狗进程，确认 watchdog inactive，再启动无喂狗的硬件到期实验。
   请求8秒，驱动实际返回10秒；本轮没有调用用户态 recovery reboot。
5. 硬件复位后，平板实际进入原厂 recovery，ADB 状态为 recovery，
   原厂4.4.83内核及`/sbin/recovery`确认。
6. 在原厂 recovery 核对 boot/kernel/resource/recovery/uboot/trust，
   六个哈希均与原厂备份一致。
7. 再跑 Linux 安装与完整 Android 回滚的只读预检，备份/镜像/物理分区均匹配。
   不执行 boot/system 写入。

证据：

- `analysis/recovery-fallback-latest.json`
- `analysis/recovery-fallback-20261126-153750/`
- `analysis/recovery-preflight-20261126-1545/`
- 模块源码 `kernel/m10-recovery-fallback-test.c`
- 构建记录 `artifacts/recovery-fallback/build.json`

这解决了一个具体问题：在主线 Linux 用户态不再喂狗时，原厂引导器
确实能根据易失恢复标记进入原厂 recovery，而不必先回 Android。

## 还没有完成的首启保护

上述是 RAM 独立实验，不是已通过 eMMC 首启的完整启动保护。
正式 r9 的 syscon-reboot-mode 仍有`eben,watchdog-fallback-normal`，
正式 initramfs 也还没有跨 switch_root 的首启确认/限时恢复守护进程。
不能把独立模块测试的成功套到已有安装镜像上。

`install-manifest.json`新增：

- `recovery_hardware_reset_experiment`：记录本轮实际通过的实验和内核哈希；
- `firstboot_recovery_protection_verified=false`：现有正式候选尚未集成完整保护；
- `firstboot_protection_remaining`：列出未完成项。

安装脚本继续允许只读安装预检和 Android 回滚；
安装`--write`现在明确要求完整首启保护通过。原厂恢复路径不受该门槛限制。

## 下一版需要集成的行为

启动入口在挂载 eMMC 根文件系统之前设置 recovery 回退标记并接管硬件 watchdog；
跨 switch_root 后继续维持有限的验收期限。失败应尽力完成文件系统写回与只读重挂，
请求 recovery；真正卡死时由不再喂狗的硬件计时器复位。
不能直接复制 RAM 根里不处理落盘的强制重启助手。

首次确认需核对：

- 根文件系统确实是预期的 eMMC system，标识和哈希对应同一安装包；
- 图形、USB/SSH可用，文件写入与重启后保留通过；
- 用户或主机明确确认成功后，才取消限时验收、验证watchdog停用，
  再清除易失 recovery 回退标记；
- 下一次启动仍有保护，直到首启保护的持久状态设计经过验证。

还要在与安装镜像完全相同的内核/DT/initramfs/rootfs组合上，分别验证
限时失败、硬件超时、成功确认和正常重启。之前的硬件测试只覆盖其中一个底层分支。

本轮不修改 Android boot/system/userdata/loader，不将用户“弄别的”解释为永久刷写授权。
