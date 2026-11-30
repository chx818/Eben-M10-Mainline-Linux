# M10 日用文件系统支持

2026-11-28。当前实机为 `7.3.6-m10 #14`，本地交付内核目录为
`artifacts/boot-daily-storage-v3/`。FUSE原本已内建；本次补齐遗漏的日用功能和用户空间工具。

## 已完成

- exFAT、NTFS3、MBR/GPT解析、UTF-8与中文代码页、ext2兼容。
- FUSE保持内建，补齐FUSE2兼容库、FUSE3工具和ntfs-3g。
- USB HID键鼠及UAS保留开启；未对外接键鼠/UAS硬盘进行实物验收。
- autofs、ISO9660/Joliet、UDF及SquashFS的zlib/lz4/zstd支持。
- `CONFIG_BLK_DEV_WRITE_MOUNTED=y`，解决实测ntfs-3g块设备挂载EBUSY。
- 内核与19个树内模块配套编译，匹配split BTF；保留已验证的充电及功放模块。
- GPS DTB和initramfs与此前版本逐字节相同，显示、充电和GPS服务配置保留。

实机启动后无线网卡、SSH、桌面进程和充电模块正常，启动守护已确认，
看门狗inactive、recovery回退标记已清除。临时三分钟自动回退服务也已移除。
USB数据拔插稳定性仍是原有独立待办，本次未将其标为解决。

## 实机测试

`analysis/filesystem-tests.json`记录了以下九项通过：

| 测试 | 结果 |
| --- | --- |
| MBR + FAT32 | 中文文件名、写入、卸载重挂读回通过 |
| GPT + exFAT | 中文文件名、写入、卸载重挂读回通过 |
| NTFS3 | 中文文件名、写入、卸载重挂读回通过 |
| NTFS-3G / fuseblk | 中文文件名、写入、卸载重挂读回通过 |
| ext4 / ext2 | 两项均通过写入、重挂和读回 |
| 普通用户FUSE | m10用户bindfs挂载及中文文件写入、读回通过 |
| ISO9660/Joliet | 只读挂载、Unicode文件名及内容通过 |
| UDF | 中文文件名、写入、卸载重挂读回通过 |

测试仅创建并格式化自己的临时普通镜像文件，没有格式化真实分区或外接存储。
普通用户bindfs测试使用`--no-allow-other`，没有放宽全局FUSE权限。
AppImage还依赖其自身架构和其他库，不能以FUSE通过保证任意AppImage可运行。

## 模块匹配和回退

第一版#11仅更新内核而沿用旧模块，导致mac80211的split BTF校验失败：
`failed to validate module [mac80211] BTF: -22`。已从原厂recovery恢复#10并重新构建配套模块，
#13恢复网卡；#14进一步解决ntfs-3g兼容，全部九项测试通过。
HID/UAS不是本次网卡故障的日志所指原因，按用户要求保留。

首启确认前守护会预设recovery回退，手动重启也可能进入recovery；
此前那次进入recovery不能误写为15分钟超时，因为用户重启发生在15分钟之前。
#14现已完成确认，相关证据为`analysis/daily-storage-v3-confirmed.txt`。

旧#10完整boot：`backups/mobian-before-daily-storage/boot-full.img`（32MiB），
SHA256 `4500567acb8702ac33ac57f6abd29a55325f5c658b278f8a5854cfd14ad775c3`。
同目录`modules.tar.gz`为旧模块备份。回退时boot和模块应作为一组，
实机备份位于`/var/lib/m10-backups/before-daily-storage/`。

## 本地交付与重建

主刷机文件仍是`artifacts/mobian-m10-boot.img`和`artifacts/mobian-m10-rootfs.img.gz`，
哈希以`artifacts/install-manifest.json`为准。完整rootfs同步了配套模块和全部工具；
`storage-package-state.json`中pending为空。GPS按需服务、GeoClue及用户位置缓存隐私规则保留。

配置片段为`kernel/daily-storage.config`，可在已正常工作的M10内核配置上应用：

```sh
KERNEL_SRC=/path/to/m10-linux KERNEL_OUT=/path/to/m10-output \
  sh tools/apply-daily-storage-config.sh
make -C "$KERNEL_SRC" O="$KERNEL_OUT" ARCH=arm64 \
  CROSS_COMPILE=aarch64-linux-gnu- -j6 Image modules
```

必须同时安装同次构建的模块、modules.builtin及相关元数据并运行depmod，
不能只因`uname -r`相同就沿用旧split-BTF模块。
工作区入口`tools/build_daily_storage.py`转到最新配套构建脚本；
`tools/finalize_daily_storage.py --offline`将本地已装齐工具的rootfs同步到当前配套内核，
随后`tools/validate_package.py`检查并压缩。离线模式并不表示缺包可以忽略。
公开目录仅包含本次配置增量、参考配置、应用脚本和测试，不是完整内核源码发行。
