#!/bin/sh
# SPDX-License-Identifier: MIT
# Apply only the daily-storage additions to a configured, already working M10 kernel.
set -eu
: "${KERNEL_SRC:?Set the existing M10 kernel source path}"
: "${KERNEL_OUT:?Set its configured output path}"
pkg=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
[ -f "$KERNEL_OUT/.config" ]
cp "$KERNEL_OUT/.config" "$KERNEL_OUT/config.before-daily-storage"
while IFS= read -r line; do
    case "$line" in CONFIG_*=*) ;; *) continue ;; esac
    key=${line%%=*}
    key=${key#CONFIG_}
    value=${line#*=}
    if [ "$value" = y ]; then
        "$KERNEL_SRC/scripts/config" --file "$KERNEL_OUT/.config" --enable "$key"
    else
        value=${value#\"}
        value=${value%\"}
        "$KERNEL_SRC/scripts/config" --file "$KERNEL_OUT/.config" --set-str "$key" "$value"
    fi
done < "$pkg/kernel/daily-storage.config"
make -C "$KERNEL_SRC" O="$KERNEL_OUT" ARCH=arm64 CROSS_COMPILE="${CROSS_COMPILE:-aarch64-linux-gnu-}" olddefconfig
python3 - "$pkg/kernel/daily-storage.config" "$KERNEL_OUT/.config" <<'PY'
import sys
from pathlib import Path
def parse(p):
    return dict(s.split('=',1) for s in Path(p).read_text().splitlines() if s.startswith('CONFIG_'))
expected,actual=map(parse,sys.argv[1:])
for key,value in expected.items():
    if actual.get(key)!=value:raise SystemExit('Unmet config: '+key)
print('Daily storage options validated; compile and repack with the matching M10 DT/initramfs next.')
PY
