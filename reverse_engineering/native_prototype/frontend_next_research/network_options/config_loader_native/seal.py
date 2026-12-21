"""Seal or recheck the loader source/host/compile checkpoint without editing old evidence."""
from pathlib import Path
import hashlib,json,sys
HERE=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
target=HERE/'handoff.json'
if '--verify' in sys.argv:
    data=json.loads(target.read_text())
    for row in data['files']:assert Path(row['path']).stat().st_size==row['bytes'] and sha(row['path'])==row['sha256'],row['path']
    for name,h in data['inputs'].items():assert sha(name)==h,name
    print(json.dumps(dict(status='verified',files=len(data['files']),inputs=len(data['inputs']))));raise SystemExit
if target.exists():raise FileExistsError(target)
inputs={};reports={}
for name in ('verification.json','xbox_compile.json'):
    report=json.loads((HERE/name).read_text());assert report['status'] in ('passed','compiled');reports[name]=report
    for path,h in report['source_pins'].items():assert sha(path)==h,path;inputs[path]=h
verification=reports['verification.json']
assert verification['original_cases']==len(verification['records']) and verification['native_boundary_cases']==len(verification['native_boundaries'])
review=HERE.parents[3]/'private_server/reviews/config_loader_01.json'
assert review.exists(),review
review_data=json.loads(review.read_text());assert review_data['verdict']=='no_concrete_mismatch',review_data['verdict']
inputs[str(review)]=sha(review)
# host.exe is a rebuilt artifact whose PE timestamp changes per compile; exclude it from the immutable list.
rows=[dict(path=str(p),bytes=p.stat().st_size,sha256=sha(p)) for p in sorted(HERE.iterdir()) if p.is_file() and p.name not in ('handoff.json','host.exe')]
data=dict(schema=1,status='source_host_compile_checkpoint',files=rows,inputs=inputs,
    original_cases=verification['original_cases'],native_boundary_cases=verification['native_boundary_cases'],original_instructions=verification['original_instructions'],compared_bytes=verification['compared_bytes'],
    object_bytes=reports['xbox_compile.json']['object_bytes'],maximum_static_frame_bytes=reports['xbox_compile.json']['maximum_static_frame_bytes'],
    actual_emulator_executed=False,original_ps2_runtime_observed=False,
    scope=verification['scope'])
target.write_text(json.dumps(data,indent=2)+'\n');print(json.dumps(dict(status='sealed',files=len(rows),bytes=sum(r['bytes'] for r in rows))))
