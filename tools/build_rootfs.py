#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Build a Mobian 13 Phosh root filesystem for the Eben M10.

The script starts from the *official* Mobian Rockchip image (verified SHA-256),
copies its ext4 root partition into a new, larger image, applies the board
overlay, installs the matching kernel modules, and creates a first-boot user.

Run as root inside Linux (WSL2 is supported).  On x86_64 hosts the arm64
rootfs is entered through qemu-user-static/binfmt.

Credentials:
    M10_PASSWORD (recommended) or --password.  If omitted, a random password is
    generated and written to $M10_BUILD_DIR/initial-password.txt (mode 0600).
    The account is marked for a password change at first login either way.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import lzma
import os
import secrets
import shutil
import string
import subprocess
import tempfile
from pathlib import Path

from m10_common import (
    BUILD, DIST, DOWNLOADS, KERNEL_OUT, KERNEL_RELEASE, KERNEL_SRC, MOBIAN_IMAGE,
    MOBIAN_PARTITION_BYTES, MOBIAN_SHA256, REPO, require_root, run, sha256_file,
)
from build_helpers import compile_helpers
from build_id import compute_build_id

OFFICIAL_OFFSET = 1048576 * 512
STORAGE_PACKAGES = [
    "fuse3", "libfuse2t64", "exfatprogs", "dosfstools", "ntfs-3g", "udisks2",
    "gvfs-backends", "gvfs-fuse", "fdisk", "bindfs", "genisoimage", "udftools",
]


def chroot_resolv_conf() -> str:
    """Reuse the build host's resolvers inside the chroot.

    WSL/NAT and container hosts frequently block public resolvers; the host's
    own /etc/resolv.conf contains the resolver that actually works there.
    """
    servers = []
    try:
        for line in Path("/etc/resolv.conf").read_text().splitlines():
            parts = line.split()
            if len(parts) >= 2 and parts[0] == "nameserver":
                if parts[1] not in servers:
                    servers.append(parts[1])
    except OSError:
        pass
    if not servers:
        servers = ["1.1.1.1", "8.8.8.8"]
    return "".join("nameserver %s\n" % server for server in servers[:3])

def random_password(length: int = 16) -> str:
    alphabet = string.ascii_letters + string.digits + "-_"
    return "".join(secrets.choice(alphabet) for _ in range(length))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--official-image", type=Path, default=DOWNLOADS / MOBIAN_IMAGE)
    parser.add_argument("--image", type=Path, default=BUILD / "mobian-m10-rootfs.img")
    parser.add_argument("--output", type=Path, default=DIST / "mobian-m10-rootfs.img.gz")
    parser.add_argument("--size-gib", type=int, default=6)
    parser.add_argument("--password", help="initial password (prefer M10_PASSWORD)")
    parser.add_argument("--no-force-password-change", action="store_true",
                        help="do not expire the initial password (recommended for public "
                             "prebuilt images with a documented default password)")
    parser.add_argument("--auto-confirm-boot", action="store_true",
                        help="allow m10-boot-health to auto-confirm first boot once "
                             "Phosh/phoc/DRM/SSH are up")
    parser.add_argument("--no-gps", action="store_true")
    parser.add_argument("--no-storage", action="store_true")
    parser.add_argument("--aic8800-dir", type=Path, default=None,
                        help="directory with prebuilt AIC8800 .ko modules")
    parser.add_argument("--keep-uncompressed", action="store_true")
    parser.add_argument("--force", action="store_true", help="recreate the partition image")
    args = parser.parse_args()

    require_root()
    official = args.official_image.expanduser().resolve()
    image = args.image.expanduser().resolve()
    output = args.output.expanduser().resolve()
    size = args.size_gib * 1024 ** 3
    if size < MOBIAN_PARTITION_BYTES:
        raise SystemExit("--size-gib is smaller than the official Mobian partition")
    if not official.exists():
        raise SystemExit(f"official image missing: {official}\n"
                         "Run: python3 tools/fetch_official.py")
    if sha256_file(official) != MOBIAN_SHA256:
        raise SystemExit("official Mobian image SHA-256 mismatch")

    password = args.password or os.environ.get("M10_PASSWORD")
    generated = False
    if not password:
        password = random_password()
        generated = True
    if len(password) < 6:
        raise SystemExit("password must be at least 6 characters")
    force_change = not (args.no_force_password_change
                        or os.environ.get("M10_FORCE_PASSWORD_CHANGE") == "0")
    auto_confirm = (args.auto_confirm_boot
                    or os.environ.get("M10_AUTO_CONFIRM_BOOT") == "1")
    if any(character in password for character in ":\n\r"):
        raise SystemExit("password must not contain ':', CR or LF (chpasswd input)")

    BUILD.mkdir(parents=True, exist_ok=True)
    systemd_analyze = shutil.which("systemd-analyze")
    if not systemd_analyze:
        raise SystemExit("systemd-analyze not found; install systemd on the build host")

    guard = BUILD / "bin/m10-boot-guard"
    gps_power = BUILD / "bin/m10-gps-power"
    if not guard.exists() or not gps_power.exists():
        compile_helpers(BUILD / "bin")
    image_kernel = KERNEL_OUT / "arch/arm64/boot/Image"
    dtb = KERNEL_OUT / "arch/arm64/boot/dts/rockchip/rk3399-m10-mobian-gps.dtb"
    for path in (image_kernel, dtb, guard, gps_power):
        if not path.exists():
            raise SystemExit(f"missing input: {path}")

    image.parent.mkdir(parents=True, exist_ok=True)
    if image.exists() and not args.force:
        print(f"reusing existing rootfs image: {image}")
    else:
        if image.exists():
            image.unlink()
        print(f"copying official ext4 partition -> {image} ({size // 1024**3} GiB)")
        zeros = bytes(4 * 1024 * 1024)
        with lzma.open(official, "rb") as source, image.open("wb") as destination:
            source.seek(OFFICIAL_OFFSET)
            remaining = MOBIAN_PARTITION_BYTES
            while remaining:
                data = source.read(min(len(zeros), remaining))
                if not data:
                    raise SystemExit("official image partition is truncated")
                if data == zeros[:len(data)]:
                    destination.seek(len(data), 1)
                else:
                    destination.write(data)
                remaining -= len(data)
            destination.truncate(size)
        run(["e2fsck", "-pf", str(image)], check=False)
        run(["resize2fs", str(image)])
        run(["tune2fs", "-U", "random", "-L", "mobian_m10", str(image)])

    root = Path(tempfile.mkdtemp(prefix="m10-rootfs-", dir=BUILD))
    loop = subprocess.check_output(["losetup", "--find", "--show", str(image)]).decode().strip()
    mounted = False
    mounts: list[Path] = []
    build_id = ""
    try:
        subprocess.run(["mount", loop, str(root)], check=True)
        mounted = True
        build_id = compute_build_id(image_kernel, dtb)

        for path in (REPO / "overlay").rglob("*"):
            relative = path.relative_to(REPO / "overlay")
            target = root / relative
            if path.is_dir():
                target.mkdir(parents=True, exist_ok=True)
            elif path.is_file():
                target.parent.mkdir(parents=True, exist_ok=True)
                if target.is_symlink():
                    target.unlink()
                shutil.copy2(path, target)
                executable = (str(relative).startswith("usr/libexec/")
                              or str(relative).startswith("usr/lib/systemd/system-sleep/"))
                target.chmod(0o755 if executable else
                             0o440 if str(relative).startswith("etc/sudoers.d/") else 0o644)
        (root / "etc/eben-m10-build-id").write_text(build_id + "\n")
        auto_confirm_file = root / "etc/eben-m10-auto-confirm"
        if auto_confirm:
            auto_confirm_file.write_text(build_id + "\n")
        elif auto_confirm_file.exists():
            auto_confirm_file.unlink()
        shutil.copy2(guard, root / "usr/sbin/m10-boot-guard")
        (root / "usr/sbin/m10-boot-guard").chmod(0o755)
        if not args.no_gps:
            shutil.copy2(gps_power, root / "usr/libexec/m10-gps-power")
            (root / "usr/libexec/m10-gps-power").chmod(0o755)

        # Install the exact modules built with this kernel.
        run(["make", "-C", str(KERNEL_SRC), f"O={KERNEL_OUT}", "ARCH=arm64",
             f"CROSS_COMPILE={os.environ.get('M10_CROSS_COMPILE', 'aarch64-linux-gnu-')}",
             f"INSTALL_MOD_PATH={root}", "modules_install"])
        module_dir = root / "lib/modules" / KERNEL_RELEASE
        for link in ("build", "source"):
            if (module_dir / link).is_symlink():
                (module_dir / link).unlink()

        if args.aic8800_dir:
            # AIC8800D80 USB Wi-Fi/Bluetooth: out-of-tree modules, firmware
            # and the udev rule that ejects the loader volume.
            extra = module_dir / "extra"
            extra.mkdir(parents=True, exist_ok=True)
            for module in sorted(args.aic8800_dir.glob("*.ko")):
                shutil.copy2(module, extra / module.name)
            aic_fw = REPO / "drivers/aic8800/fw"
            if aic_fw.is_dir():
                fw_root = root / "usr/lib/firmware"
                fw_root.mkdir(parents=True, exist_ok=True)
                for path in aic_fw.rglob("*"):
                    if path.is_file():
                        target = fw_root / path.relative_to(aic_fw)
                        target.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(path, target)
            rule = REPO / "drivers/aic8800/aic.rules"
            if rule.is_file():
                target = root / "etc/udev/rules.d/90-aic8800.rules"
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(rule, target)

        firmware = REPO / "firmware"
        if firmware.is_dir():
            (root / "usr/lib/firmware").mkdir(parents=True, exist_ok=True)
            for path in firmware.rglob("*"):
                if path.is_file():
                    target = root / "usr/lib/firmware" / path.relative_to(firmware)
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(path, target)

        (root / "boot").mkdir(exist_ok=True)
        shutil.copy2(image_kernel, root / "boot/vmlinuz-m10")
        shutil.copy2(dtb, root / "boot/rk3399-m10.dtb")

        policy = root / "usr/sbin/policy-rc.d"
        original_policy = policy.read_bytes() if policy.exists() else None
        policy.write_text("#!/bin/sh\nexit 101\n")
        policy.chmod(0o755)
        resolv = root / "etc/resolv.conf"
        original_resolv = os.readlink(resolv) if resolv.is_symlink() else None
        original_resolv_bytes = None
        if not resolv.is_symlink() and resolv.is_file():
            original_resolv_bytes = resolv.read_bytes()
        if resolv.is_symlink() or resolv.exists():
            resolv.unlink()
        resolv.write_text(chroot_resolv_conf())

        for name in ("dev", "proc", "sys"):
            subprocess.run(["mount", "--rbind", "/" + name, str(root / name)], check=True)
            subprocess.run(["mount", "--make-rslave", str(root / name)], check=True)
            mounts.append(root / name)

        # On hosts behind a proxy (or with broken IPv6) apt inside the chroot
        # needs explicit settings; M10_APT_PROXY overrides the environment.
        apt_proxy = (os.environ.get("M10_APT_PROXY")
                     or os.environ.get("https_proxy")
                     or os.environ.get("http_proxy"))
        apt_conf = root / "etc/apt/apt.conf.d/99-m10-build-proxy"
        apt_lines = ['Acquire::ForceIPv4 "true";\n']
        if apt_proxy:
            apt_lines.append('Acquire::http::Proxy "%s";\n' % apt_proxy)
            apt_lines.append('Acquire::https::Proxy "%s";\n' % apt_proxy)
        apt_conf.write_text("".join(apt_lines))
        build_apt_conf = apt_conf
        environment = {key: value for key, value in os.environ.items()
                       if not key.lower().endswith("_proxy")
                       and key not in ("M10_PASSWORD", "M10_USER")}
        environment["DEBIAN_FRONTEND"] = "noninteractive"
        run(["chroot", str(root), "apt-get", "-o", "Acquire::Retries=3", "update"],
            env=environment)
        packages = ["openssh-server", "systemd-resolved", "sudo"]
        if args.aic8800_dir:
            packages.append("eject")
        if not args.no_gps:
            packages += ["gpsd", "gpsd-clients", "geoclue-2.0"]
        if not args.no_storage:
            packages += STORAGE_PACKAGES
        run(["chroot", str(root), "apt-get", "-o", "Dpkg::Options::=--force-confold",
             "-y", "--no-install-recommends", "install", *packages], env=environment)
        run(["chroot", str(root), "depmod", "-a", KERNEL_RELEASE])

        # Rename the image's default Mobian user without discarding home defaults.
        if subprocess.run(["chroot", str(root), "id", "m10"],
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode:
            run(["chroot", str(root), "usermod", "-l", "m10", "-d", "/home/m10", "-m", "mobian"])
            run(["chroot", str(root), "groupmod", "-n", "m10", "mobian"])
        subprocess.run(["chroot", str(root), "chpasswd"],
                       input=("m10:" + password + "\n").encode(), check=True)
        if force_change:
            run(["chroot", str(root), "chage", "-d", "0", "m10"])
        else:
            run(["chroot", str(root), "chage", "-d", "-1", "m10"])
            motd = root / "etc/motd"
            note = ("\nErenEben M10 Mobian: default account 'm10'. "
                    "Please change your password with `passwd`.\n")
            existing_motd = motd.read_text(errors="replace") if motd.exists() else ""
            if "Please change your password" not in existing_motd:
                motd.write_text(existing_motd + note)
        run(["chroot", str(root), "passwd", "-l", "root"])
        run(["chroot", str(root), "usermod", "-aG",
             "sudo,audio,video,input,render,netdev", "m10"])

        for unit in ("mobile-usb-gadget.service", "mobile-usb-network-setup.service",
                     "eg25-manager.service", "systemd-repart.service",
                     "systemd-battery-check.service"):
            run(["systemctl", "--root=" + str(root), "mask", unit])
        for unit in ("m10-usb-gadget.service", "m10-audio-defaults.service",
                     "m10-boot-validation.service", "m10-perf-tune.service",
                     "m10-bluetooth-visible.service",
                     "m10-usb-link-watch.service", "ssh.service",
                     "systemd-networkd.service", "systemd-resolved.service",
                     "serial-getty@ttyGS0.service", "greetd.service",
                     "m10-growfs.service"):
            run(["systemctl", "--root=" + str(root), "enable", unit])
        if not args.no_gps:
            subprocess.run(["systemctl", "--root=" + str(root), "disable", "gpsd.service"],
                           check=False)
            for unit in ("gpsd.socket", "gpsd-geoclue-bridge.socket"):
                run(["systemctl", "--root=" + str(root), "enable", unit])
        run(["systemctl", "--root=" + str(root), "set-default", "graphical.target"])
        for unit in ("sleep.target", "suspend.target", "hibernate.target",
                     "hybrid-sleep.target", "suspend-then-hibernate.target"):
            run(["systemctl", "--root=" + str(root), "mask", unit])

        for path in (root / "etc/ssh").glob("ssh_host_*"):
            if path.is_file():
                path.unlink()
        (root / "etc/machine-id").write_text("")
        dbus_id = root / "var/lib/dbus/machine-id"
        if dbus_id.exists() or dbus_id.is_symlink():
            dbus_id.unlink()
        dbus_id.symlink_to("/etc/machine-id")

        if original_policy is None:
            policy.unlink()
        else:
            policy.write_bytes(original_policy)
        resolv.unlink()
        if original_resolv:
            resolv.symlink_to(original_resolv)
        elif original_resolv_bytes is not None:
            resolv.write_bytes(original_resolv_bytes)
        else:
            resolv.write_text(chroot_resolv_conf())

        run(["chroot", str(root), "apt-get", "clean"], env=environment)
        if build_apt_conf.exists():
            build_apt_conf.unlink()
        verify_units = ["m10-usb-gadget.service", "m10-audio-defaults.service",
                        "m10-boot-validation.service", "m10-growfs.service"]
        if not args.no_gps:
            verify_units += ["m10-gps-power.service", "gpsd.service",
                             "gpsd-geoclue-bridge.socket", "gpsd-idle-ctl.service"]
        run([systemd_analyze, "--man=no", "--root=" + str(root), "verify", *verify_units],
            stdout=subprocess.PIPE)
        run(["sync", "-f", str(root)])
    finally:
        try:
            build_apt_conf.unlink()
        except (NameError, OSError):
            pass
        for path in reversed(mounts):
            subprocess.run(["umount", "-R", str(path)], check=True)
        if mounted:
            subprocess.run(["umount", str(root)], check=True)
        subprocess.run(["losetup", "-d", loop], check=True)
        shutil.rmtree(root, ignore_errors=True)

    check = subprocess.run(["e2fsck", "-pf", str(image)])
    if check.returncode not in (0, 1):
        raise SystemExit("adapted Mobian filesystem check failed")

    output.parent.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256()
    with image.open("rb") as source, output.open("wb") as raw:
        with gzip.GzipFile(filename="", mode="wb", fileobj=raw, compresslevel=1, mtime=0) as target:
            for block in iter(lambda: source.read(4 * 1024 * 1024), b""):
                digest.update(block)
                target.write(block)
    if generated:
        secret = BUILD / "initial-password.txt"
        secret.write_text(password + "\n")
        secret.chmod(0o600)
        print(f"initial password written to {secret} (change at first login)")

    manifest = {
        "distribution": "Official Mobian 13 Phosh with the Eben M10 overlay",
        "build_id": build_id,
        "official_image_sha256": MOBIAN_SHA256,
        "rootfs_file": output.name,
        "rootfs_size": image.stat().st_size,
        "rootfs_sha256": digest.hexdigest(),
        "compressed_size": output.stat().st_size,
        "compressed_sha256": sha256_file(output),
        "kernel_release": KERNEL_RELEASE,
        "kernel_sha256": sha256_file(image_kernel),
        "dtb_sha256": sha256_file(dtb),
        "root_device": "/dev/mmcblk0p15",
        "root_label": "mobian_m10",
        "gps_enabled": not args.no_gps,
        "storage_packages": not args.no_storage,
        "aic8800_usb_wifi_bluetooth": bool(args.aic8800_dir),
        "password_forced_change": force_change,
        "password_authentication": True,
        "auto_confirm_first_boot": auto_confirm,
        "userdata_erase_required": True,
        "device_boot_tested": False,
        "notes": "Flashing the rootfs replaces the userdata partition. Keep a full "
                 "stock/userdata backup; the installer must ask for explicit consent.",
    }
    (output.parent / "rootfs-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    (output.parent / "SHA256SUMS.rootfs").write_text(
        f"{manifest['compressed_sha256']}  {output.name}\n")
    if not args.keep_uncompressed:
        image.unlink()
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
