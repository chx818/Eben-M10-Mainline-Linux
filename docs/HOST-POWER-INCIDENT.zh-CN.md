# Windows 主机休眠事件（2026-11-26）

时间均为香港时间（UTC+8）。

Windows System 日志确认：

| 时间 | 事件 | 已知事实 |
|---|---|---|
| 10:38:14 | Kernel-Power 187 | `ibmpmsvc.exe` 调用系统睡眠 API |
| 10:38:17 | Kernel-Power 42 | 进入睡眠，原因为 Application API |
| 10:39:36 | Kernel-Power 507 | 从 Modern Standby 退出，原因为 Resume from Hibernate |
| 10:39:39 | Power-Troubleshooter 1 | 报告刚才的低功耗恢复，唤醒来源 Unknown |

事件 187 记录的调用程序位于：

```text
\Windows\System32\DriverStore\FileRepository\ibmpmdrv.inf_amd64_317aadafb86018c3\x64\ibmpmsvc.exe
```

这是联想电源管理服务。现有证据能确认调用程序，不能进一步确定触发它的具体策略、
合盖/人体感应事件或软件操作；也不能把这次主机休眠归因于平板测试或编译负载。
已检查的交流电源空闲睡眠时间为 0，直流为 600 秒；
本次日志直接记录 Application API，不能仅以空闲超时解释。

10:38 前后调试连接中断受到这次主机休眠干扰，后续 Windows 显示 USB 描述符读取失败。
这是重要的关联证据，但尚未单独复现并证明主机恢复一定造成 USB 故障。
更早约 10:05 的 GUI USB 枚举异常发生在此次休眠前，需要单独继续验证。

原始筛选事件保存在 `analysis/windows-suspend-20261126.json`。

## 本轮采取的措施

启动 `tools/hold_windows_awake.py`，限时两小时申请防止空闲睡眠及屏幕自动熄灭。
该请求随进程退出自动释放，没有修改 Windows 电源方案、停用联想服务或更改注册表。
运行状态见 `analysis/windows-awake-request.json`。

该请求不保证阻止用户/应用明确发起的睡眠；不能据此声称已经彻底修复主机休眠。
停止请求可创建 `analysis/windows-awake-request.stop`，或结束记录中的专用进程。
在后续写入测试中仍需保持主机供电和 USB 连接稳定。
