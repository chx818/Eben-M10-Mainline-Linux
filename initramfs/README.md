# 初始化内存盘

`init` 是首启守护的入口：挂载 `/dev`、`/proc`、`/sys`，启动 900 秒硬件
watchdog，校验 `mmcblk0p15` 的物理位置、分区名和文件系统标签，然后
`switch_root` 到 Mobian 根分区。失败时把易失的 reboot-mode 设为
`recovery`，回到平板保留的原厂 recovery。

`busybox` 是 Alpine BusyBox 1.37.0 的 aarch64 静态构建，来自
<https://busybox.net/downloads/busybox-1.37.0.tar.bz2>（GPL-2.0）。
它没有被修改；如需替换，设置 `M10_BUSYBOX=/path/to/busybox`。

`tools/build_boot.py` 会创建 applet 符号链接、编译好的
`m10-boot-guard` / `m10-reboot-mode`、以及 `etc/eben-m10-build-id`，
再用 cpio + gzip 打包进 Android boot 镜像。
