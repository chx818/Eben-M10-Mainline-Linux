# SPDX-License-Identifier: MIT
"""On-device filesystem tests using only newly created disposable image files."""
import hashlib,json,os,shutil,subprocess,tempfile,time
from pathlib import Path

if os.geteuid():raise SystemExit('Root required')
if Path('/etc/eben-m10-rootfs').read_text().strip()!='eben-m10':raise SystemExit('Wrong device')
base=Path(tempfile.mkdtemp(prefix='m10-fs-check-',dir='/var/tmp'))
mount=base/'mount';mount.mkdir()
loop=None;mounted=False
results={'kernel':subprocess.check_output(['uname','-a']).decode().strip(),'external_devices_formatted':False,'tests':[]}
payload=bytes(range(256))*513
filename='\u4e2d\u6587-test-\u2713.bin'

def run(command,**kwargs):
    try:
        return subprocess.run(command,check=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=90,**kwargs)
    except subprocess.CalledProcessError as error:
        print('COMMAND_FAILED',command,error.stdout.decode(errors='replace'),flush=True)
        raise

def attach(image,partition=False):
    global loop
    cmd=['losetup','--find','--show']+(['--partscan'] if partition else [])+[str(image)]
    loop=run(cmd).stdout.decode().strip()
    assert loop.startswith('/dev/loop')
    backing=Path('/sys/class/block')/Path(loop).name/'loop/backing_file'
    assert Path(backing.read_text().strip()).resolve()==image.resolve()
    if partition:
        block=Path(loop+'p1')
        for _ in range(25):
            if block.exists():break
            time.sleep(.1)
        assert block.is_block_device(),'Partition parser did not create p1'
        return str(block)
    return loop

def detach():
    global loop
    if loop:run(['losetup','-d',loop]);loop=None

def new_image(name,size=128*1024**2):
    image=base/(name+'.img')
    with image.open('wb') as stream:stream.truncate(size)
    return image

def rw_test(name,format_command,filesystem,partition_label=None,mount_options=None):
    global mounted
    image=new_image(name)
    if partition_label:
        partition_type='c' if partition_label=='dos' else 'EBD0A0A2-B9E5-4433-87C0-68B6B72699C7'
        run(['sfdisk',str(image)],input=f'label: {partition_label}\nstart=2048,size=245760,type={partition_type}\n'.encode())
    target=attach(image,bool(partition_label))
    run([*format_command,target])
    # Wait for udev/udisks probes to release the freshly formatted loop block.
    run(['udevadm','settle','--timeout=10'])
    time.sleep(.5)
    command=['mount','-t',filesystem]
    if mount_options:command+=['-o',mount_options]
    command += [target,str(mount)]
    run(command);mounted=True
    (mount/filename).write_bytes(payload)
    run(['sync','-f',str(mount)])
    kind=subprocess.check_output(['findmnt','-n','-o','FSTYPE','--target',str(mount)]).decode().strip()
    run(['umount',str(mount)]);mounted=False
    run(command);mounted=True
    assert (mount/filename).read_bytes()==payload
    (mount/filename).unlink()
    run(['umount',str(mount)]);mounted=False
    detach()
    # Only the exact image created under this temporary test directory is removed.
    image.unlink()
    results['tests'].append({'name':name,'pass':True,'mounted_type':kind,'chinese_unicode_name_roundtrip':True,'persistent_read_write':True,'partition_table':partition_label})
    print('FILESYSTEM_PASS',name,kind,flush=True)

try:
    rw_test('mbr-vfat',['mkfs.vfat','-F','32'],'vfat','dos','utf8=1')
    rw_test('gpt-exfat',['mkfs.exfat'],'exfat','gpt')
    rw_test('ntfs3',['mkntfs','-F','-Q'],'ntfs3',None,'iocharset=utf8')
    rw_test('ntfs-userspace-fuse',['mkntfs','-F','-Q'],'ntfs-3g')
    rw_test('ext4',['mkfs.ext4','-q','-F'],'ext4')
    rw_test('ext2-compat',['mkfs.ext2','-q','-F'],'ext2')
    # Non-root FUSE: m10 performs a bindfs mount, write/read and ordinary unmount.
    uid=int(subprocess.check_output(['id','-u','m10']));gid=int(subprocess.check_output(['id','-g','m10']))
    base.chmod(0o755);source=base/'fuse-source';point=base/'fuse-user';source.mkdir();point.mkdir()
    for path in (source,point):os.chown(path,uid,gid)
    run(['runuser','-u','m10','--','bindfs','--no-allow-other',str(source),str(point)]);mounted=True
    userfile=point/filename
    code='from pathlib import Path; import sys; p=Path(sys.argv[1]); p.write_bytes(b"m10-nonroot-fuse"); assert p.read_bytes()==b"m10-nonroot-fuse"'
    run(['runuser','-u','m10','--','python3','-c',code,str(userfile)])
    assert (source/filename).read_bytes()==b'm10-nonroot-fuse'
    actual=subprocess.check_output(['findmnt','-n','-o','FSTYPE','--target',str(point)]).decode().strip()
    run(['runuser','-u','m10','--','fusermount3','-u',str(point)]);mounted=False
    results['tests'].append({'name':'non-root-fuse-bindfs','pass':True,'mounted_type':actual,'uid':uid,'chinese_unicode_name_roundtrip':True,'read_write':True})
    # Canned ISO image: verify Joliet Unicode and read-only mounting.
    image=base/'test.iso';run(['genisoimage','-quiet','-J','-R','-o',str(image),str(source)])
    target=attach(image);run(['mount','-t','iso9660','-o','ro',target,str(mount)]);mounted=True
    assert (mount/filename).read_bytes()==b'm10-nonroot-fuse'
    run(['umount',str(mount)]);mounted=False;detach();image.unlink()
    results['tests'].append({'name':'iso9660-joliet','pass':True,'unicode_name_read':True,'readonly':True})
    rw_test('udf',['mkudffs','--utf8'],'udf')
    results['fuse_device']=Path('/dev/fuse').is_char_device()
    results['all_passed']=True
    Path('/tmp/m10-filesystem-test-result.json').write_text(json.dumps(results,indent=2)+'\n')
    print('ALL_FILESYSTEM_TESTS_PASSED',json.dumps(results),flush=True)
except Exception as error:
    results['all_passed']=False
    results['error']=str(error)
    Path('/tmp/m10-filesystem-test-result.json').write_text(json.dumps(results,indent=2)+'\n')
    raise
finally:
    if mounted:
        # Resolve whichever test mount exists, without affecting unrelated mounts.
        for point in (mount,base/'fuse-user'):
            subprocess.run(['umount',str(point)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=15)
    if loop:subprocess.run(['losetup','-d',loop],timeout=15)
    # The directory was created by tempfile and contains only disposable test files.
    assert base.parent==Path('/var/tmp') and base.name.startswith('m10-fs-check-')
    if not os.path.ismount(base):shutil.rmtree(base)
