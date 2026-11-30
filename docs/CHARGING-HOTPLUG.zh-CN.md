# M10 墙充拔插后退回 2W：修复记录

更新：2026-11-27。

用户在同一充电头上确认：接墙充开机有约 10W，随后约 8W；拔下再插入只有约 2W。
检查确认 Gemini 的充电模块未回退，SHA256 仍为
`48bdf84dd7d683756e5e2406068e5949564914183da7499c2e2ce84b8bff0ae7`。

拔插记录显示：插入中断正常到达，但 extcon 对外没有发布 DCP。
使用本机 vmlinux/BTF 的结构体布局做短时只读 kprobe，确认故障现场内部状态为：
`chg_state=5`（检测完成）、`chg_type=5`（DCP）、`vbus_attached=1`，对外却 `DCP=0`。

根因是 PHY 状态机在检测过程中再次被调用时，提前锁存 vbus_attached，
导致稍后完成检测时跳过 extcon 通知。修复只允许在 notify_charger 为真时锁存连接状态。
没有把未知供电强制改成 2A，也没有改动 Gemini 的限流模块、显示 DTB 或内核配置。

补丁：`kernel/0001-phy-rockchip-usb2-publish-completed-charger-notification.patch`。
回归测试：历史开发环境中的 `test_charger_notify.py`（未随公开仓库提供，仅记录当时的验证方法）；
旧代码对“检测期间再次插入事件”失败，修复后 DCP/SDP/CDP、断开清理和普通插入通过。

实机使用 Linux 7.3.6-m10 #10，只更新 boot 和 /boot/vmlinuz-m10，未重刷 rootfs/recovery。
候选目录 `artifacts/boot-charger-notify/`；boot SHA256：
`e598677f096e8fe842ac985b8c60e9b22908ed8113597a432a6bb2b3a4d04547`。
旧 Mobian boot 的完整 32MiB 备份保存在 `backups/mobian-before-charger-fix/`，
已与设备完整分区 SHA256 对照验证，平板也有 /var/lib/m10-backups/charger-notify/ 副本。

用户已执行修复后的物理拔插，并反馈恢复正常。后台记录证实：

- 拔出：ONLINE=0、DCP=0，输入限流随后降至 450mA。
- 重新插入：BVALID 中断计数从 0 增至 2，但这次 DCP 正常恢复为 1，限流恢复 2A。
- 最后读取电池净充电电流约 +899mA，硬件看门狗 inactive。

证据：`analysis/charging-hotplug-fixed-kernel.jsonl`、
`analysis/charging-hotplug-fixed-final.txt`、`analysis/charging-phy-kprobe-confirmation.txt`。

墙充单次拔插回归通过不等于充电完整周期、温控、电脑口数据重连全部验收通过。
电脑 SDP 口物理复测仍待做；充满截止、温度限流及长测仍在总计划中。
基础完整安装包仍带 #9，已验证 #10 目前为独立 boot 更新，统一打包是交付收尾项。
