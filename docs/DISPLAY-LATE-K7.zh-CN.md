# 原始#7内核的启动后显示参数

本方案保留原始r102 boot（内核#7），不采用已撤回的#8。
实机需要的顺序是：先由原驱动建立图形输出，再调整运行中像素时钟和通道交换。
重启后的实物画面及性能必须以用户反馈验收，不能仅凭DRM状态判断。

`m10-display-late` OpenRC服务位于default runlevel。它等待已有图形输出active，
再恢复CPLL 800MHz → DIV 800MHz → FRAC 246MHz → VOP，并设置bit17。
没有DPMS熄屏/亮屏请求、没有重启图形界面、没有在启动中刷写分区。
设置过程中按需开启120秒恢复守护，成功后确认停狗。

原先只改硬件bit17，旧驱动的`regsbak`仍为0，后续显示设置会覆盖它。
`m10-display-swap-cached.ko`同时修改硬件与缓存，并使用旧驱动现有mutex/
spinlock串行化更新。它不轮询重写寄存器；卸载会恢复修改前的交换位。

该模块访问驱动私有结构，仅支持精确的
`#7 SMP PREEMPT Thu Nov 26 16:48:51 CST 2026`。
部署时已获取实机BTF，对照核验dev、regsbak、regs、reg_lock、vop_lock偏移，
模块也包含编译期布局断言和运行中设备/显示模式检查。
它是当前旧内核的兼容处理，不是可通用安装的上游驱动补丁；
更新内核后必须停用并重新适配，不能复制到其它构建使用。

部署工具：`tools/deploy_display_late.py`。
重启验证：`tools/reboot_verify_display_late.py`，运行一次会正常reboot一次。
两者均以实机当前配置为目标，不重刷boot或system。
备份位置与文件哈希见`analysis/display-late-deploy-latest.json`。
运行日志位于平板`/run/m10-display-late.log`，重启验证索引为
`analysis/display-late-reboot-latest.json`。

回到原始#7启动行为时，先通过SSH root shell执行：

```sh
rc-update del m10-display-late default
reboot
```

这样下次启动不加载这两个模块，boot保持原始r102。
运行中直接卸载会把频率和画面顺序改回，故无需为停用服务先手动卸载模块。
两套图形会话的线性输出设置独立保留。

该服务和模块目前通过SSH增量安装到实机，冻结r102 rootfs镜像尚未整合。
它们不意味着完整镜像已经重新交付；当前不建议按旧完整刷写步骤重装。
