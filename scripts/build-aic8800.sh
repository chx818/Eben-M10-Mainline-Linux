#!/bin/sh
# SPDX-License-Identifier: MIT
# Build the out-of-tree AIC8800 USB Wi-Fi/Bluetooth modules for the M10 kernel.
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
repo=$(CDPATH= cd -- "$here/.." && pwd)
. "$here/env.sh"

# Build from a copy on the native build filesystem: Kbuild does not cope with
# object files on a Windows/DrvFs mount.
src=$repo/drivers/aic8800/aic8800
work=$M10_BUILD_DIR/aic8800-build
out=$M10_BUILD_DIR/aic8800
rm -rf "$work" "$out"
mkdir -p "$out"
cp -a "$src" "$work"

make -C "$M10_KERNEL_SRC" O="$M10_KERNEL_OUT" M="$work" \
	ARCH=arm64 CROSS_COMPILE="$M10_CROSS_COMPILE" \
	CONFIG_AIC_LOADFW_SUPPORT=m CONFIG_AIC8800_WLAN_SUPPORT=m \
	-j"$M10_JOBS" modules

find "$work" -maxdepth 3 -name '*.ko' -exec cp -a {} "$out/" \;
ls -l "$out"
echo "AIC8800 modules ready: $out"
