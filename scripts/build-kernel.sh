#!/bin/sh
# SPDX-License-Identifier: MIT
# Build the Eben M10 board kernel from a clean Linux 7.3.6 source tree.
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
repo=$(CDPATH= cd -- "$here/.." && pwd)
. "$here/env.sh"

src=$M10_KERNEL_SRC
out=$M10_KERNEL_OUT
cross=$M10_CROSS_COMPILE

if [ ! -d "$src" ]; then
	python3 "$repo/tools/fetch_linux.py" --source "$src"
fi
mkdir -p "$out"

apply() {
	python3 "$repo/scripts/prepare/$1" "$src"
}

# Ordered, idempotent board preparations.  prepare_kernel includes the IOMMU
# reset quirk; the rest are separate because they touch unrelated subsystems.
apply prepare_kernel.py
apply add_early_trace.py
apply prepare_boot_fallback.py
apply prepare_display_swap.py
apply prepare_rt5651.py

# Charger-type publication fix (required for 2 A wall charging).
phy="$src/drivers/phy/rockchip/phy-rockchip-inno-usb2.c"
if ! grep -q 'notify_charger && rport->vbus_attached' "$phy"; then
	patch -p1 -d "$src" < "$repo/kernel/0001-phy-rockchip-usb2-publish-completed-charger-notification.patch"
fi

cp "$repo"/kernel/rk3399-m10*.dts* "$src/arch/arm64/boot/dts/rockchip/"
makefile="$src/arch/arm64/boot/dts/rockchip/Makefile"
for dtb in rk3399-m10-full.dtb rk3399-m10-mobian-gps.dtb; do
	if ! grep -q "$dtb" "$makefile"; then
		printf 'dtb-$(CONFIG_ARCH_ROCKCHIP) += %s\n' "$dtb" >> "$makefile"
	fi
done

# Verified hardware performance items (enabled by default; set to 0 to opt out).
# These edit the copied DTS, so they must run after the board DTS files are in the source tree.
if [ "${M10_ENABLE_HS400:-1}" = 1 ]; then
	apply prepare_hs400.py
fi
if [ "${M10_ENABLE_A72_1992:-1}" = 1 ]; then
	apply prepare_a72_1992.py
fi

cp "$repo/kernel/config-7.3.6-m10" "$out/.config"
make -C "$src" O="$out" ARCH=arm64 CROSS_COMPILE="$cross" olddefconfig
python3 "$repo/scripts/prepare/check_kernel_config.py" "$out/.config" --full

make -C "$src" O="$out" ARCH=arm64 CROSS_COMPILE="$cross" -j"$M10_JOBS" \
	Image dtbs modules

release=$(cat "$out/include/config/kernel.release")
if [ "$release" != "7.3.6-m10" ]; then
	echo "unexpected kernel release: $release" >&2
	exit 1
fi
if [ ! -f "$out/arch/arm64/boot/dts/rockchip/rk3399-m10-mobian-gps.dtb" ]; then
	echo "required GPS DTB was not built" >&2
	exit 1
fi
python3 "$repo/tools/make_legacy_entry.py" \
	--kernel "$out/arch/arm64/boot/Image" \
	--output "$out/arch/arm64/boot/Image.legacy-entry" \
	--workdir "$M10_BUILD_DIR/legacy-entry"

cp "$out/arch/arm64/boot/Image" "$M10_DIST/Image"
cp "$out/arch/arm64/boot/Image.legacy-entry" "$M10_DIST/Image.legacy-entry"
cp "$out/arch/arm64/boot/dts/rockchip/rk3399-m10-mobian-gps.dtb" "$M10_DIST/"
cp "$out/.config" "$M10_DIST/config-7.3.6-m10"
printf '%s\n' "$release" > "$M10_DIST/kernel-release.txt"
echo "kernel ready: $out (release $release)"
