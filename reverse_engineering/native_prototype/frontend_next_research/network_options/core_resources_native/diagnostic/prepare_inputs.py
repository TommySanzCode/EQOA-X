from pathlib import Path
import hashlib
import json
import os
import struct
import subprocess

HERE=Path(__file__).resolve().parent
CORE=HERE.parent
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
lookup=json.loads((CORE/'lookup_recovery.json').read_text())
original=(CORE/'original_lookup.bin').read_bytes()
assert hashlib.sha256(original).hexdigest()==lookup['output_sha256'] and lookup['cases']==135428
angles=[v[0] for v in struct.iter_unpack('<III',original)]
text='// Original caller inputs only; expected lookup outputs are not linked.\n'
for i in range(0,len(angles),8): text+='    '+', '.join(f'0x{a:08x}u' for a in angles[i:i+8])+',\n'
(HERE/'angles.inc').write_bytes(text.encode('ascii'))
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
units=[CORE/'resources.cpp',CORE/'lookup.cpp',HERE/'runner.cpp',HERE/'host.cpp']
command=['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror','-static-libgcc','-static-libstdc++',*map(str,units),'-o',str(HERE/'host.exe')]
r=subprocess.run(command,env=env,text=True,capture_output=True);(HERE/'host_compile.log').write_text(r.stdout+r.stderr);r.check_returncode()
r=subprocess.run([str(HERE/'host.exe'),str(HERE/'host_actual.bin')],env=env,text=True,capture_output=True);(HERE/'host_execution.log').write_text(r.stdout+r.stderr);r.check_returncode()
actual=(HERE/'host_actual.bin').read_bytes()
expected=(CORE/'original_table.bin').read_bytes()+original
if actual!=expected:
    i=next(i for i,(a,b) in enumerate(zip(actual,expected)) if a!=b)
    raise AssertionError(dict(first_different_byte=i,actual=actual[i:i+12].hex(),expected=expected[i:i+12].hex()))
report=dict(status='passed',cases=len(angles),output_bytes=len(actual),sha256=hashlib.sha256(actual).hexdigest(),
    source_pins={str(p):sha(p) for p in [*units,CORE/'resources.hpp',CORE/'lookup.hpp',CORE/'original_table.inc',HERE/'runner.hpp',HERE/'angles.inc',Path(__file__),CORE/'lookup_recovery.json',CORE/'original_lookup.bin',CORE/'original_table.bin']},
    scope='Same native runner intended for Xbox, compared in full with original instructions. Null, short and unaligned storage checks pass. No emulator execution yet.')
(HERE/'host_verification.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k!='source_pins'}))
