import csv,hashlib,io,json,os,struct,subprocess
from pathlib import Path
HERE=Path(__file__).resolve().parent
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
out=HERE/'startup_legal_host';out.mkdir(exist_ok=True)
sources=[HERE.parent/'native/startup.cpp',HERE.parent/'native/startup.hpp',HERE/'startup_legal_test.cpp']
exe=out/'startup_legal_test.exe'
r=subprocess.run(['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-fno-fast-math','-ffp-contract=off','-Wall','-Wextra','-Werror',str(sources[0]),str(sources[2]),'-o',str(exe)],env=env,capture_output=True,text=True)
(out/'compile.log').write_text(r.stdout+r.stderr,encoding='utf-8');r.check_returncode()
r=subprocess.run([str(exe)],env=env,capture_output=True,text=True,check=True)
(out/'results.csv').write_text(r.stdout,encoding='utf-8')
report=json.loads(r.stderr);rows=list(csv.DictReader(io.StringIO(r.stdout)))
def f32(x):return struct.unpack('<f',struct.pack('<f',x))[0]
def bits(x):return struct.unpack('<I',struct.pack('<f',x))[0]
for row in rows:
    dt=int(row['delta']);seconds=f32(f32(dt)*f32(0.001))
    opacity=1.0
    if seconds>6:opacity=f32(1-f32(seconds-6))
    elif seconds<1:opacity=seconds
    assert int(row['active'])==int(seconds<=7.5)
    assert int(row['releases'])==int(seconds>7.5)
    assert int(row['draws'])==(2 if seconds<7 else 0)
    assert int(row['opacity_bits'])==(bits(opacity) if seconds<7 else 0)
report.update(source_derived_float_cases=len(rows),first_release_delta=next(int(r['delta']) for r in rows if int(r['releases'])),
              cutoff_6000_opacity_bits=next(int(r['opacity_bits']) for r in rows if int(r['delta'])==6000),
              target_execution=False,original_execution=False,
              inputs={str(p.relative_to(HERE.parent)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sources})
(out/'verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
print(json.dumps(report))
