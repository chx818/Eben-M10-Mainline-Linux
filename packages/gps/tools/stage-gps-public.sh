#!/bin/sh
# SPDX-License-Identifier: MIT
# Stage userspace files into a mounted Mobian rootfs; never flash a block device.
set -eu
: "${DESTDIR:?Set DESTDIR to the mounted target root filesystem}"
pkg=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
out=${GPS_OUT:-"$pkg/build"}
[ -f "$DESTDIR/etc/os-release" ] || { echo 'Target rootfs missing'; exit 1; }
[ -x "$out/m10-gps-power" ] || { echo 'Build GPS power helper first'; exit 1; }
[ -x "$DESTDIR/usr/sbin/gpsd" ] || { echo 'Install gpsd in the target first'; exit 1; }
for path in \
    etc/default/gpsd \
    etc/systemd/system/m10-gps-power.service \
    etc/systemd/system/gpsd.service.d/30-m10.conf \
    etc/systemd/system/gpsd.service.d/40-m10-time-assist.conf \
    etc/systemd/system/gpsd.service.d/50-m10-ondemand.conf \
    etc/systemd/system/gpsd-geoclue-bridge.socket \
    etc/systemd/system/gpsd-geoclue-bridge@.service \
    etc/systemd/system/gpsd-idle-ctl.service \
    etc/geoclue/conf.d/50-m10-nmea.conf \
    etc/apparmor.d/local/usr.libexec.geoclue \
    etc/udev/rules.d/80-m10-gps.rules; do
    install -D -m 644 "$pkg/overlay/$path" "$DESTDIR/$path"
done
for path in \
    usr/libexec/m10-gnss-power-ctl \
    usr/libexec/m10-gnss-cache-fix \
    usr/libexec/m10-gnss-idle-watch; do
    install -D -m 755 "$pkg/overlay/$path" "$DESTDIR/$path"
done
install -D -m 755 "$out/m10-gps-power" "$DESTDIR/usr/libexec/m10-gps-power"
install -D -m 755 "$pkg/tools/m10-gnss-assist.py" "$DESTDIR/usr/libexec/m10-gnss-assist"
systemctl --root="$DESTDIR" disable gpsd.service >/dev/null 2>&1 || true
systemctl --root="$DESTDIR" enable gpsd.socket gpsd-geoclue-bridge.socket
printf 'GPS userspace staged (on-demand GeoClue + gpsd sockets). Also install the matching GPS DTB via the M10 boot-image recipe.\n'
