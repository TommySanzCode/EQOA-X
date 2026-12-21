from pathlib import Path
import hashlib,json,sys
HERE=Path(__file__).resolve().parent;destination=HERE/'records_handoff.json'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
if '--verify' in sys.argv:
    report=json.loads(destination.read_text())
    for row in report['files']:assert sha(row['path'])==row['sha256'],row['path']
    for path,h in report['inputs'].items():assert sha(path)==h,path
    print(json.dumps(dict(status='verified',files=len(report['files']),inputs=len(report['inputs']))));raise SystemExit
if destination.exists():raise FileExistsError(destination)
inputs={}
for name in ('records_verification.json','records_boundaries_verification.json','records_compile.json'):
    report=json.loads((HERE/name).read_text());assert report['status']in('passed','compiled')
    for path,h in report['source_pins'].items():assert sha(path)==h,path;inputs[path]=h
assert sha(HERE/'records_actual.bin')==sha(HERE/'records_expected.bin')
names=['RECORDS.md','records_seal.py','compile_records.py','test_records.py','test_records_boundaries.py']
names += [p.name for p in HERE.glob('records_*')if p.is_file()and p.suffix!='.exe'and p.name!='records_seal.py']
rows=[dict(path=str(HERE/name),bytes=(HERE/name).stat().st_size,sha256=sha(HERE/name))for name in sorted(set(names))]
report=dict(schema=1,status='source_host_compile_records_checkpoint',files=rows,inputs=inputs,
    original_cases=372,original_instructions=407076,original_compared_bytes=3859872,
    native_boundary_assertions=19,maximum_static_frame_bytes=60,actual_emulator_executed=False,
    original_ps2_runtime_observed=False,scope='Record loop only; file lifecycle, environment lookup and EZ enumeration remain separate work.')
destination.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(dict(status='sealed',files=len(rows),inputs=len(inputs))))
