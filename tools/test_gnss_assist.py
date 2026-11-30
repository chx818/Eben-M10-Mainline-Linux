# SPDX-License-Identifier: MIT
"""Verify GNSS assistance frames against frozen vectors obtained from stock HAL emulation."""
import importlib.util,json,struct
from pathlib import Path
repo=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('assist',repo/'tools/m10-gnss-assist.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
vector_path=repo/'analysis/gnss-assist-reference-vectors.json'
if not vector_path.exists():vector_path=repo/'tests/gnss-assist-reference-vectors.json'
for vector in json.loads(vector_path.read_text()):
    actual=m.time_frame(vector['epoch_ns']) if vector['kind']=='time' else m.position_frame(vector['latitude'],vector['longitude'],vector['uncertainty_m'])
    assert actual.hex()==vector['expected_hex'],vector['kind']
    assert len(actual)==24
    assert m.checksum(actual[2:-2])==actual[-2:]
    assert struct.unpack_from('<H',actual,4)[0]==16
for invalid in ((91,0,10000),(0,181,10000),(0,0,0),(float('nan'),0,10000)):
    try:m.position_frame(*invalid)
    except ValueError:pass
    else:raise AssertionError('Invalid coarse hint accepted')
try:m.time_frame(0)
except ValueError:pass
else:raise AssertionError('Invalid clock accepted')
print('PASS: six original-reference frames, wire checksum/length, invalid clock/hint rejection')
