# 固件

`rt2870.bin` 是 Ralink RT2870/RT3070 系列 USB Wi-Fi 网卡的固件，来自
linux-firmware。它只在使用外接 RT3370/RT2870 USB 网卡时需要。

- 上游：<https://git.kernel.org/pub/scm/linux/kernel/git/firmware/linux-firmware.git>
- 许可：`LICENCE.ralink-firmware`（允许随驱动再分发，禁止逆向工程）
- 安装位置：rootfs 的 `/usr/lib/firmware/rt2870.bin`

原厂内置 Wi-Fi/蓝牙模块的实装情况尚未确认，仓库不包含原厂无线固件。
