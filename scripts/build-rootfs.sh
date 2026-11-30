#!/bin/sh
# SPDX-License-Identifier: MIT
# Build the Mobian rootfs image.  Must run as root; sudo -E preserves M10_* vars.
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
repo=$(CDPATH= cd -- "$here/.." && pwd)
. "$here/env.sh"

if [ "$(id -u)" != 0 ]; then
	echo "Root is required for loop mounts and chroot. Re-running with sudo -E." >&2
	exec sudo -E -- "$0" "$@"
fi
if [ "${M10_ENABLE_AIC8800:-1}" = 1 ]; then
	"$repo/scripts/build-aic8800.sh"
	set -- "$@" --aic8800-dir "$M10_BUILD_DIR/aic8800"
fi
python3 "$repo/tools/build_rootfs.py" "$@"
