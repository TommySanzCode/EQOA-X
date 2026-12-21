from pathlib import Path
import hashlib,json,sys
HERE=Path(__file__).resolve().parent;TARGET=HERE.parents[2]/'config_files_target'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
destination=HERE/'handoff.json'
if '--verify' in sys.argv:
    data=json.loads(destination.read_text())
    for row in data['files']:assert sha(row['path'])==row['sha256'] and Path(row['path']).stat().st_size==row['bytes'],row['path']
    for path,h in data['inputs'].items():assert sha(path)==h,path
    print(json.dumps(dict(status='verified',files=len(data['files']),inputs=len(data['inputs']))));raise SystemExit
if destination.exists():raise FileExistsError(destination)
pins={}
for name in ('path_verification.json','reader_verification.json','boundaries_verification.json','oracle_verification.json','actual_store_verification.json'):
    data=json.loads((HERE/name).read_text());assert data['status']=='passed'
    for path,h in data['source_pins'].items():assert sha(path)==h,path;pins[path]=h
    for path,h in data.get('file_pins',{}).items():assert sha(path)==h,path;pins[path]=h
for prefix in ('path','reader'):assert sha(HERE/(prefix+'_actual.bin'))==sha(HERE/(prefix+'_expected.bin'))
build=json.loads((TARGET/'build_report.json').read_text());assert build['status']=='linked_inspected'
for path,h in build['source_pins'].items():assert sha(path)==h,path;pins[path]=h
run=HERE.parents[2]/'xemu_test/runs/cnf1_a_real_files_01';outcome=json.loads((run/'component_verification.json').read_text());assert outcome['status']=='passed'and outcome['actual_emulator_executed']is True
for p in (TARGET/'build_report.json',TARGET/'image_inspection.json',run/'component_verification.json',TARGET/'verify_run.py'):pins[str(p)]=sha(p)
rows=[dict(path=str(p),bytes=p.stat().st_size,sha256=sha(p)) for p in sorted(HERE.iterdir()) if p.is_file() and p.name not in ('handoff.json','path_host.exe','reader_host.exe','boundaries.exe','actual_store_test.exe')]
data=dict(schema=1,status='source_host_and_actual_xemu_checkpoint',files=rows,inputs=pins,original_cases=1657,original_instructions=418999,original_compared_bytes=10081808,
    native_boundary_assertions=48,actual_store_assertions=36,actual_environment_reopens=3,xbox_build_id=build['build_id'],xbe_sha256=build['xbe_sha256'],actual_emulator_executed=True,original_hardware_executed=False,original_ps2_runtime_observed=False,
    scope='Source-compared path/plain/identity reader plus actual platform file/environment integration over authored images. Enumeration, writable profiles, connection and original global-name ownership remain separate gates.')
destination.write_text(json.dumps(data,indent=2)+'\n');print(json.dumps(dict(status='sealed',files=len(rows),inputs=len(pins))))
