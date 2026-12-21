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
for name in('verification.json','boundaries_verification.json','xbox_compile.json'):
 r=json.loads((HERE/name).read_text());assert r['status']in('passed','compiled');reports[name]=r
 for p,h in r['source_pins'].items():assert sha(p)==h,p;inputs[p]=h
assert sha(HERE/'timers.obj')==reports['xbox_compile.json']['object_sha256']
for name in('timers.obj','timers.su'):inputs[str(HERE/name)]=sha(HERE/name)
files=[dict(path=str(p),bytes=p.stat().st_size,sha256=sha(p))for p in sorted(HERE.iterdir())if p.is_file()and p.suffix in('.cpp','.hpp','.py','.json','.md','.sh')]
r=dict(schema=1,status='source_host_compile_canonical_timer_checkpoint',files=files,inputs=inputs,source_cases=272,source_states=385,original_instructions=34094,compared_numeric_words=443717,native_boundary_assertions=52,maximum_static_frame_bytes=76,actual_emulator_executed=False,original_ps2_runtime_observed=False,scope='Direct queue/global/node bytes with explicit actual allocator/lifetime/callback services. No retained scene, actual platform time, root class gate, emulator or full UI claim.')
DEST.write_text(json.dumps(r,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps(dict(status='sealed',files=len(files),inputs=len(inputs))))
