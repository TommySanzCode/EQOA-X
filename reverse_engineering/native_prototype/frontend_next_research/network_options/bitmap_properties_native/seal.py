from pathlib import Path
import hashlib,json,subprocess,sys
HERE=Path(__file__).resolve().parent;DEST=HERE/'handoff.json'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
if '--verify'in sys.argv:
 r=json.loads(DEST.read_text())
 for row in r['files']:assert sha(row['path'])==row['sha256'],row['path']
 for p,h in r['inputs'].items():assert sha(p)==h,p
 print(json.dumps(dict(status='verified',files=len(r['files']),inputs=len(r['inputs']))));raise SystemExit
if DEST.exists():raise FileExistsError(DEST)
subprocess.run([sys.executable,'-B',str(HERE/'generate.py'),'--verify'],check=True)
inputs={}
for name in('verification.json','boundaries_verification.json','xbox_compile.json','metadata.json','derivation.json'):
 r=json.loads((HERE/name).read_text())
 for p,h in r['source_pins'].items():assert sha(p)==h,p;inputs[p]=h
assert sha(HERE/'actual.bin')==sha(HERE/'expected.bin')
for name in('actual.bin','expected.bin','fixtures.json','properties.obj'):inputs[str(HERE/name)]=sha(HERE/name)
files=[dict(path=str(p),bytes=p.stat().st_size,sha256=sha(p))for p in sorted(HERE.iterdir())if p.is_file()and p.suffix in('.cpp','.hpp','.py','.json','.inc','.md','.sh')and p.name!='fixtures.json']
report=dict(schema=1,status='source_host_compile_bitmap_properties_checkpoint',files=files,inputs=inputs,original_cases=172,original_instructions=5408400,original_compared_bytes=649472,native_boundary_assertions=15,maximum_static_frame_bytes=40,actual_emulator_executed=False,original_ps2_runtime_observed=False,scope='Bitmap property/default dispatch only; retained scene factory, class hooks, resources, packets, notifications and rendering remain separate.')
DEST.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8');print(json.dumps(dict(status='sealed',files=len(files),inputs=len(inputs))))
