# SPDX-License-Identifier: MIT
"""Summarize GPS/BDS signal quality via gpsd, without saving positions or NMEA lines."""
import argparse,collections,json,socket,time
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--seconds',type=int,default=60);p.add_argument('--output',default='/tmp/m10-gnss-signal.json');a=p.parse_args()
stats={};valid=bad=fixes=0;end=time.monotonic()+a.seconds
with socket.create_connection(('127.0.0.1',2947),timeout=5) as s:
 s.settimeout(2);s.sendall(b'?WATCH={"enable":true,"json":false,"raw":2};\n');buffer=b''
 while time.monotonic()<end:
  try:chunk=s.recv(65536)
  except socket.timeout:continue
  if not chunk:break
  buffer+=chunk
  while b'\n' in buffer:
   line,buffer=buffer.split(b'\n',1);line=line.strip()
   if not line.startswith(b'$') or b'*' not in line:continue
   body,check=line[1:].rsplit(b'*',1);checksum=0
   for b in body:checksum^=b
   try:ok=checksum==int(check[:2],16)
   except ValueError:ok=False
   if not ok:bad+=1;continue
   valid+=1;f=body.split(b',');kind=f[0].decode(errors='replace');talker=kind[:2]
   if kind.endswith('RMC') and len(f)>2 and f[2]==b'A':fixes+=1
   if not kind.endswith('GSV') or len(f)<4:continue
   row=stats.setdefault(talker,{'gsv_sentences':0,'max_reported_visible':0,'signal_samples':0,'max_cn0':None,'cn0_sum':0,'satellites_with_cn0':set()})
   row['gsv_sentences']+=1
   try:row['max_reported_visible']=max(row['max_reported_visible'],int(f[3] or 0))
   except ValueError:pass
   for i in range(4,len(f)-3,4):
    if not f[i+3]:continue
    try:value=float(f[i+3])
    except ValueError:continue
    if value<=0:continue
    row['signal_samples']+=1;row['cn0_sum']+=value;row['max_cn0']=max(row['max_cn0'] or 0,value);row['satellites_with_cn0'].add(f[i].decode(errors='replace'))
for row in stats.values():
 row['satellites_with_cn0']=sorted(row['satellites_with_cn0']);row['mean_cn0']=round(row.pop('cn0_sum')/row['signal_samples'],2) if row['signal_samples'] else None
result={'duration':a.seconds,'valid_nmea':valid,'invalid_nmea':bad,'rmc_valid_fixes':fixes,'by_talker':stats,'coordinates_retained':False}
Path(a.output).write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
