# SPDX-License-Identifier: MIT
"""Replace the DTB in an existing checked M10 boot image, preserving its kernel/init."""
import argparse
import hashlib
import json
from pathlib import Path
from android_boot_image import pack, unpack
from rockchip_images import resource

p=argparse.ArgumentParser()
p.add_argument('--base-boot',type=Path,required=True)
p.add_argument('--dtb',type=Path,required=True)
p.add_argument('--output',type=Path,required=True)
a=p.parse_args()
base=a.base_boot.read_bytes()
kernel,initramfs,_=unpack(base)
dtb=a.dtb.read_bytes()
if dtb[:4]!=b'\xd0\x0d\xfe\xed':raise SystemExit('Not a flattened device tree')
rsce=resource(dtb)
boot=pack(kernel,initramfs,rsce)
if len(boot)%4096:
    rsce+=bytes(-len(boot)%4096)
    boot=pack(kernel,initramfs,rsce)
assert unpack(boot)==[kernel,initramfs,rsce]
assert len(boot)<32*1024**2
assert boot[64:576]==base[64:576]
a.output.write_bytes(boot)
print(json.dumps({'file':a.output.name,'size':len(boot),'sha256':hashlib.sha256(boot).hexdigest(),
                  'kernel_and_initramfs_unchanged':True,'device_tested':False},indent=2))
