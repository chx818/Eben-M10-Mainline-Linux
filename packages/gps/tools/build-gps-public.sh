#!/bin/sh
# SPDX-License-Identifier: MIT
# Build GPS additions against an existing working M10 kernel tree/output.
set -eu
: "KERNEL_SRC:?Set KERNEL_SRC to the working M10 Linux source tree}"
: "KERNEL_OUT:?Set KERNEL_OUT to its configured build output}"
CROSS_COMPILE=${CROSS_COMPILE:-aarch64-linux-gnu-}
export CROSS_COMPILE
pkg=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
out=${GPS_OUT:-"$pkg/build"}
mkdir -p "$out"
dts="$KERNEL_SRC/arch/arm64/boot/dts/rockchip"
for name in rk3399-m10.dts rk3399-m10-full.dts rk3399-m10-usba-test.dts rk3399-m10-integrated.dts rk3399-m10-regulators.dtsi rk3399-m10-mobian-gps.dts; do
    cp "$pkg/kernel/$name" "$dts/$name"
done
if ! grep -q rk3399-m10-mobian-gps.dtb "$dts/Makefile"; then
    printf '\ndtb-$(CONFIG_ARCH_ROCKCHIP) += rk3399-m10-mobian-gps.dtb\n' >> "$dts/Makefile"
fi
make -C "$KERNEL_SRC" O="$KERNEL_OUT" ARCH=arm64 CROSS_COMPILE="$CROSS_COMPILE" rockchip/rk3399-m10-mobian-gps.dtb
cp "$KERNEL_OUT/arch/arm64/boot/dts/rockchip/rk3399-m10-mobian-gps.dtb" "$out/"
"${CROSS_COMPILE}gcc" -std=gnu11 -Os -static -Wall -Wextra -Werror "$pkg/kernel/m10-gps-power.c" -o "$out/m10-gps-power"
printf 'Built GPS DTB and power helper in %s. This command did not flash a device.\n' "$out"
