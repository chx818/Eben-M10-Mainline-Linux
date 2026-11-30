#!/bin/sh
# SPDX-License-Identifier: MIT
# Shared defaults for the M10 build scripts. Source this file, do not run it.
set -eu
repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
: "${M10_BUILD_DIR:=$HOME/m10-build}"
: "${M10_KERNEL_SRC:=$M10_BUILD_DIR/linux-7.3.6}"
: "${M10_KERNEL_OUT:=$M10_BUILD_DIR/kernel-out}"
: "${M10_DIST:=$repo/dist}"
: "${M10_DOWNLOADS:=$M10_BUILD_DIR/downloads}"
: "${M10_CROSS_COMPILE:=aarch64-linux-gnu-}"
: "${M10_JOBS:=$(getconf _NPROCESSORS_ONLN 2>/dev/null || echo 4)}"
: "${M10_ENABLE_AIC8800:=1}"
export M10_BUILD_DIR M10_KERNEL_SRC M10_KERNEL_OUT M10_DIST M10_DOWNLOADS
export M10_CROSS_COMPILE M10_JOBS M10_ENABLE_AIC8800
mkdir -p "$M10_BUILD_DIR" "$M10_KERNEL_OUT" "$M10_DIST" "$M10_DOWNLOADS"
