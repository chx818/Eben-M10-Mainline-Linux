#!/bin/sh
# SPDX-License-Identifier: MIT
# Build kernel, boot image and rootfs in order.
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
"$here/build-kernel.sh"
"$here/build-boot.sh"
"$here/build-rootfs.sh"
