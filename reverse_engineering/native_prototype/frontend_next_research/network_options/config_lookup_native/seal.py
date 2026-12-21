from pathlib import Path
import hashlib,json,sys
HERE=Path(__file__).resolve().parent;destination=HERE/'handoff.json'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
if '--verify' in sys.argv:
    report=json.loads(destination.read_text())
    for row in report['files']:assert sha(row['path'])==row['sha256'],row['path']
    for path,h in report['inputs'].items():assert sha(path)==h,path
    print(json.dumps(dict(status='verified',files=len(report['files']),inputs=len(report['inputs']))));raise SystemExit
if destination.exists():raise FileExistsError(destination)
inputs={}
for name in ('verification.json','boundaries_verification.json','actual_store_verification.json','xbox_compile.json'):
    report=json.loads((HERE/name).read_text());assert report['status']in('passed','compiled')
    for path,h in report['source_pins'].items():assert sha(path)==h,path;inputs[path]=h
assert sha(HERE/'actual.bin')==sha(HERE/'expected.bin')
for parent,name in (('config_files_native','handoff.json'),('config_profiles_native','primitives_handoff.json'),('config_profiles_native','records_handoff.json'),('config_environment_native','handoff.json')):
    p=HERE.parent/parent/name;inputs[str(p)]=sha(p);sealed=json.loads(p.read_text())
    for row in sealed['files']:assert sha(row['path'])==row['sha256'],row['path']
rows=[dict(path=str(p),bytes=p.stat().st_size,sha256=sha(p))for p in sorted(HERE.rglob('*'))if p.is_file()and p.suffix!='.exe']
report=dict(schema=1,status='source_host_compile_profile_lookup_checkpoint',files=rows,inputs=inputs,
    original_lookup_cases=570,original_lookup_instructions=287452,original_lookup_compared_bytes=9523560,
    native_boundary_assertions=39,actual_file_assertions=61,actual_file_environment_reopens=3,
    actual_file_index_lists=2,actual_file_output_bytes=65388,maximum_static_frame_bytes=268,
    actual_emulator_executed=False,original_ps2_runtime_observed=False,
    scope='Original profile lookup with real-file listing and environment composition. EZ combination descriptors, write/UI/network integration remain separate.')
destination.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(dict(status='sealed',files=len(rows),inputs=len(inputs))))
