"""Seal isolated source/host/compile-only Pane pipeline; no target execution."""
from pathlib import Path
import hashlib,json,sys
HERE=Path(__file__).resolve().parent;DEST=HERE/'handoff.json'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
if '--verify'in sys.argv:
 r=json.loads(DEST.read_text())
 for row in r['files']:assert sha(row['path'])==row['sha256'],row['path']
 for p,h in r['inputs'].items():assert sha(p)==h,p
 print(json.dumps(dict(status='verified',files=len(r['files']),inputs=len(r['inputs']))));raise SystemExit
if DEST.exists():raise FileExistsError(DEST)
inputs={}
for name,status in(('verification.json','passed'),('boundaries_verification.json','passed'),('target/verification.json','compiled')):
 p=HERE/name;r=json.loads(p.read_text());assert r['status']==status;inputs[str(p)]=sha(p)
 for path,h in r['source_pins'].items():assert sha(path)==h,path;inputs[path]=h
files=[dict(path=str(p),bytes=p.stat().st_size,sha256=sha(p))for p in sorted(HERE.rglob('*'))if p.is_file()and not any(x in('__pycache__',)for x in p.relative_to(HERE).parts)and p.suffix in('.cpp','.hpp','.py','.json','.md','.sh')]
report=dict(schema=1,status='source_host_compile_only',files=files,inputs=inputs,source_cases=1200,original_instructions=88116,compared_bytes=29366400,native_boundary_assertions=87,actual_emulator_executed=False,integrated=False,original_hardware_tested=False,scope=__doc__+' Color/geometry/parent/submission callbacks are controlled isolated services, not actual product completion. Every real owner remains required.')
DEST.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps(dict(status='sealed',files=len(files),inputs=len(inputs))))
