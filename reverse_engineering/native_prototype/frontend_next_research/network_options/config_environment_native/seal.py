"""Seal or recheck the environment source/host/compile checkpoint without editing old evidence."""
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
for name in ('verification.json','boundaries_verification.json','xbox_compile.json'):
    report=json.loads((HERE/name).read_text());assert report['status'] in ('passed','compiled');reports[name]=report
    for path,h in report['source_pins'].items():assert sha(path)==h,path;inputs[path]=h
verification=reports['verification.json']
assert sha(HERE/'actual.bin')==sha(HERE/'expected.bin')==verification['actual_sha256']
unvisited={k:v['unvisited'] for k,v in verification['new_span_coverage'].items() if v['unvisited']}
# 0x6d50/0x6d54: a null first attachment reference cannot exist in a parsed interface node; 0x6528-0x6544: the DIAL mode strings have no recovered caller.
assert unvisited=={'0x6c80':['0x6d50','0x6d54'],'0x642c':['0x6528','0x652c','0x6530','0x6534','0x6538','0x653c','0x6540','0x6544']},unvisited
review=HERE.parents[3]/'private_server/reviews/config_environment_01.json'
assert review.exists(),review
review_data=json.loads(review.read_text());assert review_data['verdict'] in ('no_concrete_mismatch','mismatches_corrected'),review_data['verdict']
for m in review_data.get('confirmed_mismatches',[]):assert m['resolution']['corrected_environment_sha256']==sha(HERE/'environment.hpp'),m['claim'][:80]
inputs[str(review)]=sha(review)
rows=[dict(path=str(p),bytes=p.stat().st_size,sha256=sha(p)) for p in sorted(HERE.iterdir()) if p.is_file() and p.name not in ('handoff.json','host.exe','boundaries.exe')]
data=dict(schema=1,status='source_host_compile_checkpoint',files=rows,inputs=inputs,
    original_cases=verification['cases'],original_instructions=verification['original_instructions'],compared_bytes=verification['compared_bytes'],
    new_span_coverage=verification['new_span_coverage'],native_boundary_assertions=reports['boundaries_verification.json']['assertions'],
    object_bytes=reports['xbox_compile.json']['object_bytes'],maximum_static_frame_bytes=reports['xbox_compile.json']['maximum_static_frame_bytes'],
    actual_emulator_executed=False,original_ps2_runtime_observed=False,scope=verification['scope'])
target.write_text(json.dumps(data,indent=2)+'\n');print(json.dumps(dict(status='sealed',files=len(rows),bytes=sum(r['bytes'] for r in rows))))
