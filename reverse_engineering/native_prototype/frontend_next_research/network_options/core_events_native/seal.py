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
assert sha(HERE/'actual.bin')==sha(HERE/'expected.bin')
assert sha(HERE/'inputs.bin')==reports['verification.json']['fixture_sha256']
assert sha(HERE/'events.obj')==reports['xbox_compile.json']['object_sha256']
for name in('actual.bin','expected.bin','inputs.bin','events.obj','events.su'):inputs[str(HERE/name)]=sha(HERE/name)
files=[dict(path=str(p),bytes=p.stat().st_size,sha256=sha(p))for p in sorted(HERE.iterdir())if p.is_file()and p.suffix in('.cpp','.hpp','.py','.json','.md','.sh')]
r=dict(schema=1,status='source_host_compile_core_events_checkpoint',files=files,inputs=inputs,source_cases=reports['verification.json']['cases'],original_instructions=reports['verification.json']['original_instructions'],compared_bytes=reports['verification.json']['compared_bytes'],native_boundary_assertions=98,maximum_static_frame_bytes=reports['xbox_compile.json']['maximum_static_frame_bytes'],actual_emulator_executed=False,original_ps2_runtime_observed=False,scope='Core and initialized Button event handlers; real timers/callback/root/hit owners remain external. Standalone checkpoint, no full UI claim. Additional target qualification lives outside this immutable folder.')
DEST.write_text(json.dumps(r,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps(dict(status='sealed',files=len(files),inputs=len(inputs))))
