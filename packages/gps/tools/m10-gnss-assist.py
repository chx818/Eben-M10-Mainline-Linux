# SPDX-License-Identifier: MIT
"""M10 TD1030-compatible volatile time/coarse-position assistance.
Only two frame types reconstructed and checked against stock HAL output.
No reset, erase, flash, baud-rate, or constellation configuration commands.
"""
import argparse,datetime,fcntl,json,math,os,select,struct,subprocess,termios,time
from pathlib import Path

SYNC=b'\x23\x3e'
def checksum(data):
    a=b=0
    for byte in data:a=(a+byte)&255;b=(b+a)&255
    return bytes((a,b))
def frame(message,payload):
    body=bytes((4,message))+struct.pack('<H',len(payload))+payload
    return SYNC+body+checksum(body)
def time_frame(epoch_ns):
    seconds,nano=divmod(epoch_ns,1000000000)
    utc=datetime.datetime.fromtimestamp(seconds,datetime.timezone.utc)
    if not 2024<=utc.year<=2099:raise ValueError('Clock outside supported range')
    # Match original gettimeofday(): nanoseconds are quantized to microseconds.
    nano=nano//1000*1000
    payload=bytes((4,))+struct.pack('<H',utc.year)+bytes((utc.month,utc.day,utc.hour,utc.minute,utc.second))+struct.pack('<II',nano,3000000000)
    return frame(2,payload)
def position_frame(latitude,longitude,uncertainty_m):
    if not all(math.isfinite(v) for v in (latitude,longitude,uncertainty_m)):raise ValueError('Non-finite hint')
    if not -90<=latitude<=90 or not -180<=longitude<=180:raise ValueError('Position hint out of range')
    if not 1000<=uncertainty_m<=1000000:raise ValueError('Use honest coarse uncertainty 1km..1000km')
    single=struct.unpack('<f',struct.pack('<f',uncertainty_m))[0]
    scaled=struct.unpack('<f',struct.pack('<f',single*100.0))[0]
    return frame(1,struct.pack('<iiiI',int(longitude*10000000),int(latitude*10000000),0,int(scaled)))

def ensure_exclusive_device():
    if os.geteuid():raise RuntimeError('Root required')
    if b'rockchip,rk3399-m10\0' not in Path('/sys/firmware/devicetree/base/compatible').read_bytes():raise RuntimeError('Wrong board')
    target=os.stat('/dev/ttyS3').st_rdev
    for process in Path('/proc').iterdir():
        if not process.name.isdigit() or int(process.name)==os.getpid():continue
        try:
            for fd in (process/'fd').iterdir():
                try:
                    st=fd.stat()
                    if st.st_rdev==target and st.st_rdev:raise RuntimeError('UART3 in use; stop gpsd and hold GPS power before injection')
                except FileNotFoundError:pass
        except (FileNotFoundError,PermissionError):continue

def exchange(packets):
    ensure_exclusive_device()
    fd=os.open('/dev/ttyS3',os.O_RDWR|os.O_NOCTTY|os.O_NONBLOCK)
    saved=termios.tcgetattr(fd)
    result={'written_bytes':0,'sent_frame_types':[],'binary_replies':[], 'valid_nmea_during_exchange':0,'receiver_ack':False,'coordinates_retained':False}
    try:
        fcntl.ioctl(fd,termios.TIOCEXCL)
        attrs=list(saved);attrs[6]=list(saved[6]);attrs[0]=attrs[1]=attrs[3]=0
        attrs[2]=termios.CS8|termios.CREAD|termios.CLOCAL
        attrs[4]=attrs[5]=termios.B9600;attrs[6][termios.VMIN]=0;attrs[6][termios.VTIME]=0
        termios.tcsetattr(fd,termios.TCSANOW,attrs)
        for packet in packets:
            view=memoryview(packet);deadline=time.monotonic()+2
            while view:
                if time.monotonic()>deadline:raise RuntimeError('UART write timeout')
                _,ready,_=select.select([], [fd], [], .2)
                if ready:
                    n=os.write(fd,view);view=view[n:];result['written_bytes']+=n
            result['sent_frame_types'].append([packet[2],packet[3]])
        buffer=b'';end=time.monotonic()+5
        while time.monotonic()<end:
            ready,_,_=select.select([fd],[],[],.25)
            if not ready:continue
            data=os.read(fd,65536)
            if not data:continue
            buffer+=data
            # NMEA is counted by checksum, never retained in logs.
            while True:
                sync=buffer.find(SYNC);nmea=buffer.find(b'$')
                if nmea>=0 and (sync<0 or nmea<sync):
                    finish=buffer.find(b'\n',nmea)
                    if finish<0:break
                    line=buffer[nmea:finish].strip();buffer=buffer[finish+1:]
                    if b'*' in line:
                        body,check=line[1:].rsplit(b'*',1);value=0
                        for byte in body:value^=byte
                        try:result['valid_nmea_during_exchange']+=int(value==int(check[:2],16))
                        except ValueError:pass
                elif sync>=0:
                    if len(buffer)<sync+6:break
                    length=struct.unpack_from('<H',buffer,sync+4)[0]
                    if length>1024:buffer=buffer[sync+2:];continue
                    total=length+8
                    if len(buffer)<sync+total:break
                    packet=buffer[sync:sync+total];buffer=buffer[sync+total:]
                    if checksum(packet[2:-2])!=packet[-2:]:continue
                    typ=[packet[2],packet[3]]
                    # ACK packets contain the acknowledged class/id, not a location.
                    payload=packet[6:-2].hex() if length<=4 else None
                    result['binary_replies'].append({'class_id':typ,'payload_size':length,'short_ack_payload_hex':payload})
                    if typ==[1,1] and packet[6:8] in (b'\x04\x02',b'\x04\x01'):result['receiver_ack']=True
                else:
                    if len(buffer)>2048:buffer=buffer[-2:]
                    break
        return result
    finally:
        termios.tcsetattr(fd,termios.TCSANOW,saved)
        fcntl.ioctl(fd,termios.TIOCNXCL)
        os.close(fd)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--apply',action='store_true')
    p.add_argument('--opportunistic',action='store_true',help='Skip/fail softly so ordinary gpsd can still start')
    p.add_argument('--coarse-config',type=Path,help='Local JSON latitude/longitude/uncertainty_m; never auto-inferred')
    p.add_argument('--output',type=Path,default=Path('/run/m10-gnss-assist-result.json'))
    args=p.parse_args()
    if not args.apply:
        print('Preview only. Frame types: 04/02 UTC time; optional 04/01 coarse position.');return
    sync=subprocess.check_output(['timedatectl','show','-p','NTPSynchronized','--value'],timeout=5).decode().strip()
    if sync!='yes':
        if args.opportunistic:
            print('M10 assistance skipped: clock not NTP-synchronized; ordinary gpsd unchanged');return
        raise RuntimeError('Refusing unsynchronized clock; leave ordinary gpsd working')
    packets=[time_frame(time.time_ns())]
    if args.coarse_config:
        hint=json.loads(args.coarse_config.read_text());packets.append(position_frame(float(hint['latitude']),float(hint['longitude']),float(hint['uncertainty_m'])))
    result=exchange(packets);args.output.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
if __name__=='__main__':
    try:main()
    except Exception as error:
        if '--opportunistic' in __import__('sys').argv:
            print('M10 assistance skipped:',type(error).__name__,str(error))
        else:raise
