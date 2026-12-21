"""Seal isolated Label paint source/host/compile evidence, not target execution."""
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
inputs={};reports={}
for name,status in(('verification.json','passed'),('boundaries_verification.json','passed'),('target/verification.json','compiled')):
 p=HERE/name;r=json.loads(p.read_text());assert r['status']==status;reports[name]=r;inputs[str(p)]=sha(p)
 for path,h in r['source_pins'].items():assert sha(path)==h,path;inputs[path]=h
assert sha(HERE/'target/paint.obj')==reports['target/verification.json']['object_sha256']
for name in('paint.obj','paint.su','paint.d','readobj.txt','disassembly.txt','compile.log'):
 p=HERE/'target'/name;inputs[str(p)]=sha(p)
files=[dict(path=str(p),bytes=p.stat().st_size,sha256=sha(p))for p in sorted(HERE.rglob('*'))if p.is_file()and not any(x in('host','__pycache__')for x in p.relative_to(HERE).parts)and p.suffix in('.cpp','.hpp','.py','.json','.md','.sh')]
v=reports['verification.json'];report=dict(schema=1,status='source_host_compile_only',files=files,inputs=inputs,source_cases=v['cases'],original_instructions=v['original_instructions'],compared_bytes=v['compared_bytes'],native_boundary_assertions=reports['boundaries_verification.json']['assertions'],object_bytes=reports['target/verification.json']['object_bytes'],maximum_static_frame_bytes=reports['target/verification.json']['maximum_static_frame_bytes'],actual_emulator_executed=False,integrated=False,original_hardware_tested=False,scope=__doc__+' Actual154590/154660 arithmetic/live ordering; color/inherited/text calls remain controlled recording services here. Production font color, Primitive1564e4, text/glyph renderer and actual target execution remain required.')
DEST.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps(dict(status='sealed',files=len(files),inputs=len(inputs))))
