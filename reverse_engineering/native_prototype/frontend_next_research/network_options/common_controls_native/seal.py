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
for name in('verification.json','boundaries_verification.json','xbox_compile.json','bitmap_dependency.json'):
 r=json.loads((HERE/name).read_text());assert r['status']in('passed','compiled')
 for p,h in r['source_pins'].items():assert sha(p)==h,p;inputs[p]=h
assert sha(HERE/'actual.bin')==sha(HERE/'expected.bin');assert sha(HERE/'inputs.bin')==json.loads((HERE/'verification.json').read_text())['fixture_sha256']
for name in('actual.bin','expected.bin','inputs.bin','controls.obj'):inputs[str(HERE/name)]=sha(HERE/name)
files=[dict(path=str(p),bytes=p.stat().st_size,sha256=sha(p))for p in sorted(HERE.iterdir())if p.is_file()and p.suffix in('.cpp','.hpp','.py','.json','.md','.sh')]
report=dict(schema=1,status='source_host_compile_common_control_checkpoint',files=files,inputs=inputs,original_cases=1152,original_instructions=55441,original_compared_bytes=626688,original_words=77,native_boundary_assertions=22,maximum_static_frame_bytes=24,actual_emulator_executed=False,original_ps2_runtime_observed=False,scope='10a218/137358 ordering with declared real property/opacity services. Actual shared button/bitmap ownership and integrated scene execution remain unfinished; SPR1 boundary stays open.')
DEST.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8');print(json.dumps(dict(status='sealed',files=len(files),inputs=len(inputs))))
