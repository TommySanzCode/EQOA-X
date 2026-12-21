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
host=json.loads((HERE/'actual_store_verification.json').read_text());assert host['status']=='passed'and host['assertions']==50 and host['bytes']==3264
inputs=dict(host['source_pins'])
target=HERE.parents[2]/'combination_profiles_target';build=json.loads((target/'build_report.json').read_text());assert build['status']=='linked_inspected';inputs.update(build['source_pins'])
inputs[str(target/'build_report.json')]=sha(target/'build_report.json');inputs[str(target/'dependencies.json')]=sha(target/'dependencies.json')
for parent in ('config_lookup_native','config_enumeration_native'):
    p=HERE.parent/parent/'handoff.json';inputs[str(p)]=sha(p);report=json.loads(p.read_text())
    for row in report['files']:assert sha(row['path'])==row['sha256'],row['path']
for p,h in inputs.items():assert sha(p)==h,p
assert sha(HERE/'actual_store_descriptors.bin')==host['output_sha256']
rows=[dict(path=str(p),bytes=p.stat().st_size,sha256=sha(p))for p in sorted(HERE.rglob('*'))if p.is_file()and p.suffix!='.exe']
report=dict(schema=1,status='host_real_file_target_compiled_enumeration_checkpoint',files=rows,inputs=inputs,
    actual_file_assertions=50,actual_reopens=3,actual_output_bytes=3264,failure_scenarios=4,
    actual_emulator_executed=False,original_ps2_runtime_observed=False,
    scope='Read-only real-file descriptor composition; native ownership/address adaptations, no connection/UI/profile writing claim.')
destination.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(dict(status='sealed',files=len(rows),inputs=len(inputs))))
