# 发布产物

本目录默认不包含大镜像，只保留构建清单和校验值。镜像通过仓库的
**Releases** 页面分发；维护者的上传步骤见
[../docs/RELEASE.md](../docs/RELEASE.md)。

## 构建

```sh
./scripts/build-kernel.sh
./scripts/build-boot.sh
M10_PASSWORD='<password>' ./scripts/build-rootfs.sh
```

产物：

| 文件 | 说明 |
|---|---|
| `mobian-m10-boot.img` | Android boot 格式，写入 boot 分区（LBA 122880） |
| `mobian-m10-boot.img.gz` | 同上，gzip |
| `mobian-m10-rootfs.img.gz` | Mobian 根文件系统，写入 userdata（LBA 7144512） |
| `boot-manifest.json` | boot 的内核/DTB/ramdisk/哈希 |
| `rootfs-manifest.json` | rootfs 的官方镜像、配置、哈希 |
| `SHA256SUMS.boot` / `SHA256SUMS.rootfs` | 校验 |
| `Image` / `Image.legacy-entry` / `*.dtb` / `config-7.3.6-m10` | 内核构建产物 |

## 参考记录

[../docs/evidence/](../docs/evidence/) 中的 `install-manifest.json`、`boot-manifest.json` 等来自
2026-11-29 的开发构建（内核 #14 + daily-storage v3），用于说明当时的
镜像组成、分区和 GPS/存储选项。它们引用的镜像文件不在 git 中。

> `install-manifest.json` 的 `device_boot_tested` 等字段是当时实机状态，
> 不代表重新构建的镜像；重新构建后以新清单为准。
