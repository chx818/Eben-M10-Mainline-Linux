#!/bin/sh
# Board hook after initramfs USB networking, before root discovery.
set -eu
g=/sys/kernel/config/usb_gadget/g1
[ -d "$g/functions/rndis.usb0" ] || exit 0
udc=$(cat "$g/UDC")
[ -n "$udc" ] || udc=$(ls /sys/class/udc | head -n 1)
[ -n "$udc" ] || exit 0
echo "" > "$g/UDC"
echo 0xef > "$g/bDeviceClass"
echo 0x02 > "$g/bDeviceSubClass"
echo 0x01 > "$g/bDeviceProtocol"
echo 1 > "$g/os_desc/use"
echo 0xcd > "$g/os_desc/b_vendor_code"
echo MSFT100 > "$g/os_desc/qw_sign"
echo RNDIS > "$g/functions/rndis.usb0/os_desc/interface.rndis/compatible_id"
echo 5162001 > "$g/functions/rndis.usb0/os_desc/interface.rndis/sub_compatible_id"
[ -L "$g/os_desc/c.1" ] || ln -s "$g/configs/c.1" "$g/os_desc/c.1"
# The RAM clone test has an explicit marker. Permanent boots only expose the
# authenticated getty from OpenRC after the actual rootfs has started.
if [ -f /etc/m10-official-ready ]; then
	mkdir -p "$g/functions/acm.usb0"
	[ -L "$g/configs/c.1/acm.usb0" ] ||
		ln -s "$g/functions/acm.usb0" "$g/configs/c.1/"
fi
echo "$udc" > "$g/UDC"
if [ -f /etc/m10-official-ready ]; then
	# Redirect diagnostics to the USB shell only for the explicitly prepared
	# RAM test; stock package images contain no such marker.
	if [ -x /usr/bin/m10-init-debug ]; then
		/usr/bin/m10-init-debug
	fi
fi
