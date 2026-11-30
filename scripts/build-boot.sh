#!/bin/sh
# SPDX-License-Identifier: MIT
# Compile the static helpers and pack the M10 boot image.
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
repo=$(CDPATH= cd -- "$here/.." && pwd)
. "$here/env.sh"

python3 "$repo/tools/build_helpers.py" --output "$M10_BUILD_DIR/bin"
python3 "$repo/tools/build_boot.py" --kernel-out "$M10_KERNEL_OUT" --dist "$M10_DIST" "$@"
