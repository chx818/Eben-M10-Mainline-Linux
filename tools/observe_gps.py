# SPDX-License-Identifier: MIT
"""Observe gpsd locally, retaining counts and fix status but no position/track."""
import argparse
import collections
import json
import socket
import time
from pathlib import Path

parser=argparse.ArgumentParser()
parser.add_argument('--seconds',type=int,default=180)
parser.add_argument('--output',default='/tmp/m10-gps-observation.json')
args=parser.parse_args()
result={'duration_requested':args.seconds,'messages':{},'valid_nmea':0,'invalid_nmea':0,
        'nmea_types':{},'max_visible_satellites':0,'max_used_satellites':0,
        'max_fix_mode':0,'coordinate_fields_seen':False,'fix_samples':0,
        'devices':[],'coordinates_retained':False,
        'max_nmea_gsv_visible':0,'max_nmea_gsa_used':0,
        'rmc_valid_fixes':0,'max_nmea_gga_quality':0}
classes=collections.Counter(); sentence_types=collections.Counter()
started=time.monotonic(); end=started+args.seconds
with socket.create_connection(('127.0.0.1',2947),timeout=5) as sock:
    sock.settimeout(2)
    sock.sendall(b'?WATCH={"enable":true,"json":true,"raw":2};\n')
    buffer=b''
    next_poll=started
    next_report=started+30
    while time.monotonic()<end:
        if time.monotonic()>=next_poll:
            sock.sendall(b'?POLL;\n');next_poll=time.monotonic()+10
        try:
            data=sock.recv(65536)
            if not data:break
            buffer+=data
        except socket.timeout:continue
        while b'\n' in buffer:
            line,buffer=buffer.split(b'\n',1)
            line=line.strip()
            if line.startswith(b'$') and b'*' in line:
                try:
                    body,check=line[1:].rsplit(b'*',1)
                    checksum=0
                    for byte in body:checksum^=byte
                    if checksum==int(check[:2],16):
                        result['valid_nmea']+=1
                        sentence_types[body.split(b',')[0].decode(errors='replace')]+=1
                        fields=body.split(b',')
                        sentence=fields[0][-3:]
                        try:
                            if sentence==b'GSV' and len(fields)>3:
                                result['max_nmea_gsv_visible']=max(result['max_nmea_gsv_visible'],int(fields[3] or 0))
                            elif sentence==b'GSA':
                                result['max_nmea_gsa_used']=max(result['max_nmea_gsa_used'],sum(bool(x) for x in fields[3:15]))
                            elif sentence==b'RMC' and len(fields)>2 and fields[2]==b'A':
                                result['rmc_valid_fixes']+=1
                            elif sentence==b'GGA' and len(fields)>6:
                                result['max_nmea_gga_quality']=max(result['max_nmea_gga_quality'],int(fields[6] or 0))
                        except ValueError:pass
                    else:result['invalid_nmea']+=1
                except ValueError:result['invalid_nmea']+=1
            elif line.startswith(b'{'):
                try:record=json.loads(line)
                except (ValueError,UnicodeDecodeError):continue
                kind=record.get('class','unknown');classes[kind]+=1
                if kind=='DEVICES':
                    result['devices']=[{k:entry[k] for k in ('path','driver','bps','parity','stopbits','readonly') if k in entry} for entry in record.get('devices',[])]
                if kind=='DEVICE':
                    safe={k:record[k] for k in ('path','driver','bps','parity','stopbits','readonly') if k in record}
                    if safe and safe not in result['devices']:result['devices'].append(safe)
                records=[record]
                if kind=='POLL':records=record.get('tpv',[])+record.get('sky',[])
                for entry in records:
                    if 'mode' in entry:
                        mode=int(entry.get('mode',0));result['max_fix_mode']=max(result['max_fix_mode'],mode)
                        if mode>=2:result['fix_samples']+=1
                        if 'lat' in entry and 'lon' in entry:result['coordinate_fields_seen']=True
                    if 'satellites' in entry or 'nSat' in entry:
                        satellites=entry.get('satellites',[])
                        result['max_visible_satellites']=max(result['max_visible_satellites'],int(entry.get('nSat',len(satellites))))
                        result['max_used_satellites']=max(result['max_used_satellites'],int(entry.get('uSat',sum(bool(s.get('used')) for s in satellites))))
        if time.monotonic()>=next_report:
            print('GPS_PROGRESS',round(time.monotonic()-started),result['valid_nmea'],result['max_fix_mode'],result['max_visible_satellites'],flush=True)
            next_report=time.monotonic()+30
        # Bound memory even for malformed receiver data.
        if len(buffer)>1024**2:buffer=b''
result['elapsed_seconds']=round(time.monotonic()-started,1)
result['messages']=dict(classes);result['nmea_types']=dict(sentence_types)
Path(args.output).write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2),flush=True)
