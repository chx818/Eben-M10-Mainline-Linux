# 安全说明

## 支持范围

这是一个 WIP 的个人移植项目，没有安全更新承诺。安全相关修复会尽量
合并，但请不要把它当作有保障的生产系统。

## 报告问题

请通过仓库的 **Security → Report a vulnerability** 私下报告，不要在公开
issue 中贴出：

- 可登录的密码/哈希、SSH 密钥、Wi-Fi 配置；
- 设备序列号、MAC、IMEI、位置缓存（`/var/lib/gpsd/last_fix.json`）；
- 原厂镜像或厂商固件。

## 已知边界

- **SSH 密码认证默认开启。** 构建脚本生成随机密码并强制首次登录修改；
  不要把 22 端口暴露到公网。优先使用 USB RNDIS 或受信局域网。
- **没有安全启动/签名校验。** 设备仍使用原厂 U-Boot/trust；本项目不修改
  它们，但也不能防御能物理接触设备的人。
- **rootfs 是修改过的官方 Mobian 镜像。** 不包含私钥，SSH host key 在
  首次启动生成；`machine-id` 已重置。
- **位置缓存。** gpsd 的按需定位会在设备本地写
  `/var/lib/gpsd/last_fix.json`；默认不注入、不打包、不上传。共享日志前
  请删除。
- **首启守护只写易失 reboot-mode。** 它不会写 U-Boot/trust/recovery；失败
  时回到原厂 recovery，但这不构成防变砖保证。

## 发布前检查

维护者发布镜像前应运行：

```sh
python3 tools/check_release.py
```

并人工确认 rootfs 没有把构建机的密码、密钥、日志或位置数据带进去。
