from pathlib import Path
import hashlib,json,sys
HERE=Path(__file__).resolve().parent;destination=HERE/'primitives_handoff.json'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
if '--verify' in sys.argv:
    report=json.loads(destination.read_text())
    for row in report['files']:assert sha(row['path'])==row['sha256'],row['path']
    for path,h in report['inputs'].items():assert sha(path)==h,path
    print(json.dumps(dict(status='verified',files=len(report['files']),inputs=len(report['inputs']))));raise SystemExit
if destination.exists():raise FileExistsError(destination)
inputs={}
for name in ('verification.json','load_verification.json','boundaries_verification.json','xbox_compile.json'):
    report=json.loads((HERE/name).read_text());assert report['status']in('passed','compiled')
    for path,h in report['source_pins'].items():assert sha(path)==h,path;inputs[path]=h
assert sha(HERE/'actual.bin')==sha(HERE/'expected.bin');assert sha(HERE/'load_actual.bin')==sha(HERE/'load_expected.bin')
rows=[dict(path=str(p),bytes=p.stat().st_size,sha256=sha(p))for p in sorted(HERE.iterdir())if p.is_file()and p.suffix!='.exe']
report=dict(schema=1,status='source_host_compile_primitives_checkpoint',files=rows,inputs=inputs,original_cases=592,original_instructions=51062,original_compared_bytes=7033744,native_boundary_assertions=30,
    object_bytes=7492,maximum_static_frame_bytes=44,actual_emulator_executed=False,original_ps2_runtime_observed=False,scope='Profile index primitive dependencies only; full listing/environment lookup/EZ enumeration are not implemented.')
destination.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(dict(status='sealed',files=len(rows),inputs=len(inputs))))
