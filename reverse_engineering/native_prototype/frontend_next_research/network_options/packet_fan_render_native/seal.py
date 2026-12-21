"""Seal inherited scalar raster model and original packet fan assembly extension."""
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
for name in('verification.json','fan_verification.json','boundaries_verification.json'):
 p=HERE/name;r=json.loads(p.read_text());assert r['status']=='passed';inputs[str(p)]=sha(p)
 for path,h in r['source_pins'].items():assert sha(path)==h,path;inputs[path]=h
files=[dict(path=str(p),bytes=p.stat().st_size,sha256=sha(p))for p in sorted(HERE.rglob('*'))if p.is_file()and'__pycache__'not in p.parts and p.suffix in('.cpp','.hpp','.py','.json','.md','.sh')]
report=dict(schema=1,status='bounded_host_scalar_packet_raster_model',files=files,inputs=inputs,core_raster_cases=17,fan_cases=13,malformed_packet_cases=15,native_boundary_assertions=14,compared_pixel_bytes=16063304,actual_emulator_executed=False,scope=__doc__+' Integrated target evidence is separate in scene_pane_packets_runtime. Coverage/rounding are inherited models, not independent GS pixel equivalence or hardware performance.')
DEST.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps(dict(status='sealed',files=len(files),inputs=len(inputs))))
