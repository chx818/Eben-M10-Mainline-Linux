#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Interactive low-barrier flasher wizard for the ErenEben M10 (Mobian 13)."""
from __future__ import annotations

import os
import platform
import shutil
import subprocess
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

from install_from_recovery import find_adb

REPO = Path(__file__).resolve().parents[1]
TOOLS = REPO / "tools"
CACHE = TOOLS / ".cache"

PLATFORM_TOOLS_URLS = {
    "Windows": "https://dl.google.com/android/repository/platform-tools-latest-windows.zip",
    "Linux": "https://dl.google.com/android/repository/platform-tools-latest-linux.zip",
    "Darwin": "https://dl.google.com/android/repository/platform-tools-latest-darwin.zip",
}


def ask(prompt: str, default: str = "") -> str:
    suffix = f" [{default}]" if default else ""
    try:
        value = input(f"{prompt}{suffix}: ").strip()
    except EOFError:
        return default
    return value or default


def clean_path(raw: str) -> Path:
    text = raw.strip().strip('"').strip("'")
    return Path(text).expanduser().resolve()


def check_adb_works(adb: str) -> bool:
    try:
        subprocess.run([adb, "version"], check=True, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, timeout=10)
        return True
    except (OSError, subprocess.SubprocessError):
        return False


def ensure_adb() -> str:
    adb = find_adb()
    if check_adb_works(adb):
        return adb

    print("\n未在本机找到可用的 adb 工具。")
    system = platform.system()
    url = PLATFORM_TOOLS_URLS.get(system)
    if not url:
        raise SystemExit("请先手动安装 Android platform-tools (adb) 并将其加入 PATH。")

    choice = ask("是否自动从 Google 官方下载 Android platform-tools (约 10 MB)? (y/n)", "y")
    if choice.lower() not in ("y", "yes"):
        manual = ask("请输入 adb.exe / adb 的完整路径")
        if check_adb_works(manual):
            return manual
        raise SystemExit("找不到可用的 adb，已退出。")

    CACHE.mkdir(parents=True, exist_ok=True)
    archive = CACHE / "platform-tools.zip"
    target_dir = CACHE / "platform-tools"
    print(f"正在下载: {url}")
    urllib.request.urlretrieve(url, archive)
    if target_dir.exists():
        shutil.rmtree(target_dir)
    with zipfile.ZipFile(archive) as zf:
        zf.extractall(CACHE)
    archive.unlink(missing_ok=True)

    exe = target_dir / ("adb.exe" if os.name == "nt" else "adb")
    if os.name != "nt" and exe.exists():
        exe.chmod(0o755)
    if not check_adb_works(str(exe)):
        raise SystemExit(f"下载解压后仍无法运行: {exe}")
    print(f"已就绪: {exe}")
    return str(exe)


def find_image(filename: str) -> Path | None:
    search_roots = [
        Path.cwd(),
        REPO / "dist",
        REPO,
        Path.home() / "Downloads",
        REPO.parent / "release-assets/publish/mobian",
    ]
    for root in search_roots:
        candidate = root / filename
        if candidate.is_file():
            return candidate.resolve()
    return None


def pick_images() -> tuple[Path, Path]:
    boot = find_image("mobian-m10-boot.img")
    rootfs = find_image("mobian-m10-rootfs.img.gz")
    if boot and rootfs:
        print(f"\n自动检测到镜像:\n  boot  : {boot}\n  rootfs: {rootfs}")
        if ask("直接使用这两个镜像? (y/n)", "y").lower() in ("y", "yes"):
            return boot, rootfs

    folder_raw = ask("\n请输入存放镜像的文件夹路径（可直接把文件夹拖进窗口，留空则分别输入文件路径）")
    if folder_raw:
        folder = clean_path(folder_raw)
        b = folder / "mobian-m10-boot.img"
        r = folder / "mobian-m10-rootfs.img.gz"
        if b.is_file() and r.is_file():
            return b, r
        print("该目录下未同时找到 mobian-m10-boot.img 与 mobian-m10-rootfs.img.gz，改为逐个指定。")

    while True:
        boot_path = clean_path(ask("请输入 mobian-m10-boot.img 路径", str(boot) if boot else ""))
        if boot_path.is_file():
            break
        print(f"文件不存在: {boot_path}")
    while True:
        rootfs_path = clean_path(ask("请输入 mobian-m10-rootfs.img.gz 路径", str(rootfs) if rootfs else ""))
        if rootfs_path.is_file():
            break
        print(f"文件不存在: {rootfs_path}")
    return boot_path, rootfs_path


def wait_for_recovery(adb: str) -> None:
    print("\n请让平板进入原厂 Recovery：")
    print("  1. 长按电源键彻底关机（若刚接过线，先拔线等 3 秒）；")
    print("  2. 按住【音量上 (+)】不放，同时插上 USB 数据线；")
    print("  3. 看到屏幕进入原厂 Recovery 菜单后松手。\n")
    print("正在等待 Recovery ADB 设备连接（按 Ctrl+C 取消）...", flush=True)
    while True:
        try:
            out = subprocess.check_output(
                [adb, "get-state"], stderr=subprocess.DEVNULL, timeout=5
            ).decode().strip()
            if out == "recovery":
                print("已检测到 Recovery 设备！")
                return
            if out == "device":
                print("检测到当前处于 Android 系统，可尝试自动重启到 Recovery。")
                if ask("是否执行 adb reboot recovery ? (y/n)", "y").lower() in ("y", "yes"):
                    subprocess.run([adb, "reboot", "recovery"], check=False)
        except (OSError, subprocess.SubprocessError):
            pass
        time.sleep(2)


def run_installer(args: list[str]) -> int:
    cmd = [sys.executable, str(TOOLS / "install_from_recovery.py"), *args]
    return subprocess.run(cmd).returncode


def main() -> None:
    print("============================================================")
    print("  E人E本 M10 (RK3399) — Mobian 13 一键刷机向导")
    print("============================================================")
    print("提示：刷写前强烈建议确认重要 Android 数据已备份；")
    print("      脚本会自动备份原厂 32 MiB boot 分区，不触碰 bootloader/recovery。")

    adb = ensure_adb()
    print(f"使用 ADB: {adb}")

    print("\n请选择操作：")
    print("  [1] 一键刷入 Mobian 13（会清空 Android userdata 分区）")
    print("  [2] 仅预检设备与分区（只读，不写入任何数据）")
    print("  [3] 从本地备份恢复原厂 Android boot（退回原厂系统）")
    print("  [0] 退出")
    choice = ask("输入序号", "1")

    if choice == "0":
        return
    if choice == "3":
        wait_for_recovery(adb)
        rc = run_installer(["--adb", adb, "--restore-boot"])
        if rc != 0:
            raise SystemExit(rc)
        if ask("\n预检通过，确认将备份写回 boot 分区并重启? (输入 YES 确认)").upper() == "YES":
            raise SystemExit(run_installer(["--adb", adb, "--restore-boot", "--write"]))
        print("已取消写入。")
        return
    if choice not in ("1", "2"):
        raise SystemExit("无效选择。")

    boot, rootfs = pick_images()
    wait_for_recovery(adb)

    print("\n--- 第 1/2 步：预检设备与备份当前 boot 分区 ---")
    rc = run_installer(["--adb", adb, "--boot", str(boot), "--rootfs", str(rootfs)])
    if rc != 0:
        raise SystemExit(rc)
    if choice == "2":
        print("\n只读预检完成，未修改平板任何数据。")
        return

    print("\n警告：下一步将把 Mobian 写入 userdata 分区，清空原 Android 用户数据与软件！")
    confirm = ask("如果确定继续，请输入大写的 YES（其他任意输入取消）")
    if confirm != "YES":
        print("已取消刷机，原厂系统保持不变。")
        return

    print("\n--- 第 2/2 步：极速分块写入并逐块校验 ---")
    rc = run_installer([
        "--adb", adb, "--boot", str(boot), "--rootfs", str(rootfs),
        "--write", "--accept-data-loss",
    ])
    if rc != 0:
        raise SystemExit(rc)

    print("\n刷机完成！平板正在重启进入 Mobian 13 Phosh。")
    print("默认登录用户: m10（如使用官方预编译镜像，默认密码见对应 Release 说明，登录后建议用 passwd 修改）。")


if __name__ == "__main__":
    main()
