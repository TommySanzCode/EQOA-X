from pathlib import Path
import hashlib,json,sys
HERE=Path(__file__).resolve().parent;NATIVE=HERE.parents[2];ROOT=NATIVE.parent;TARGET=NATIVE/'scene_property_target';RUN=NATIVE/'xemu_test/runs/spr1_a_retained_scene_01';DEST=HERE/'handoff.json'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
if '--verify'in sys.argv:
 report=json.loads(DEST.read_text())
 for row in report['files']:assert sha(row['path'])==row['sha256'],row['path']
 for path,h in report['inputs'].items():assert sha(path)==h,path
 print(json.dumps(dict(status='verified',files=len(report['files']),inputs=len(report['inputs']))));raise SystemExit
if DEST.exists():raise FileExistsError(DEST)
inputs={}
for p in(TARGET/'build_report.json',TARGET/'media_a/observer_pin.json'):
 report=json.loads(p.read_text());group=report.get('source_pins',report.get('files',{}))
 for path,h in group.items():assert sha(path)==h,path;inputs[path]=h
 inputs[str(p)]=sha(p)
proof=json.loads((RUN/'component_verification.json').read_text());assert proof['status']=='passed'and proof['actual_emulator_executed']is True
assert sha(RUN/'result.json')==proof['result_sha256']and sha(RUN/'qmp.jsonl')==proof['qmp_transcript_sha256']
for row in proof['reads']:assert sha(row['path'])==row['sha256'];inputs[row['path']]=row['sha256']
for name in('component_verification.json','result.json','qmp.jsonl','completed.png','all_outputs_stable.png'):p=RUN/name;inputs[str(p)]=sha(p)
for p in(TARGET/'observer_verification.json',TARGET/'dependencies.json',TARGET/'image_inspection.json'):inputs[str(p)]=sha(p)
for name in('original_operations_verification.json','scene_sequence_verification.json'):
 r=json.loads((HERE/name).read_text());assert r['status']=='passed'
 for path,h in r.get('source_pins',r.get('inputs',{})).items():assert sha(path)==h,path;inputs[path]=h
 # Include the actual start/end snapshots used by the instruction comparison.
for p in(HERE/'host').glob('operations_*.bin'):inputs[str(p)]=sha(p)
for p in(HERE/'host').glob('scene_*.trace.bin'):inputs[str(p)]=sha(p)
current={'regression_root_scene_operations_boundaries_fixture_verification.json','original_operations_verification.json','scene_sequence_verification.json','event_catalog.json','derivation.json'}
files=[dict(path=str(p),bytes=p.stat().st_size,sha256=sha(p))for p in sorted(HERE.iterdir())if p.is_file()and(p.suffix in('.cpp','.hpp','.py','.inc','.md')or p.name in current)]
report=dict(schema=1,status='source_host_actual_xemu_scene_prefix_checkpoint',files=files,inputs=inputs,host_assertions=272,original_operation_cases=10,original_operation_instructions=2316,original_operation_compared_bytes=414136,original_scene_cases=2,original_scene_instructions=21622,original_scene_compared_bytes=58432,actual_emulator_executed=True,xemu_unique_bytes=1886952,xemu_total_compared_bytes=3773904,maximum_static_frame_bytes=684,original_hardware_observed=False,original_ps2_runtime_observed=False,scope='Retained scene property/event construction prefix through unresolved137358 common-helper owners; no full drawing, UI, profile write, connection or PS2 parity claim.')
DEST.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8');print(json.dumps(dict(status='sealed',files=len(files),inputs=len(inputs))))
