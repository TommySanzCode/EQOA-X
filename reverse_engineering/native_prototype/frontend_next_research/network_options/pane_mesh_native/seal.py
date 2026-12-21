"""Seal bounded canonical packet writers and original/numerical/failure evidence."""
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
for name in('verification.json','product_verification.json','boundaries_verification.json'):
 p=HERE/name;r=json.loads(p.read_text());assert r['status']=='passed';inputs[str(p)]=sha(p)
 for path,h in r['source_pins'].items():assert sha(path)==h,path;inputs[path]=h
files=[dict(path=str(p),bytes=p.stat().st_size,sha256=sha(p))for p in sorted(HERE.rglob('*'))if p.is_file()and'__pycache__'not in p.parts and p.suffix in('.cpp','.hpp','.py','.json','.md','.sh')]
report=dict(schema=1,status='bounded_source_host_packet_writers',files=files,inputs=inputs,source_cases=400,original_instructions=2544776,compared_bytes=9731200,finite_product_checks=3669988,native_boundary_assertions=30,actual_emulator_executed=False,scope=__doc__+' Actual linked/executed evidence is recorded separately by scene_pane_packets_runtime. Mode1 and geometry2/3 remain named gaps. Source FPU model is not PS2 runtime proof.')
DEST.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps(dict(status='sealed',files=len(files),inputs=len(inputs))))
