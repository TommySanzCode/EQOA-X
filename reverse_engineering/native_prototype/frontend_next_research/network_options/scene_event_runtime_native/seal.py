"""Seal source/host/original/actual-SEV1 evidence without changing frozen inputs."""
from pathlib import Path
import hashlib,json,sys
HERE=Path(__file__).resolve().parent;NATIVE=HERE.parents[2];TARGET=NATIVE/'scene_event_target';RUN=NATIVE/'xemu_test/runs/sev1_a_scene_events_01';DEST=HERE/'handoff.json'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
if '--verify'in sys.argv:
 r=json.loads(DEST.read_text())
 for row in r['files']:assert sha(row['path'])==row['sha256'],row['path']
 for p,h in r['inputs'].items():assert sha(p)==h,p
 print(json.dumps(dict(status='verified',files=len(r['files']),inputs=len(r['inputs']))));raise SystemExit
if DEST.exists():raise FileExistsError(DEST)
inputs={}
for name in('verification.json','original_verification.json','callback_verification.json','callback_boundaries_verification.json','owner_verification.json','xbox_qualification.json'):
 p=HERE/name;r=json.loads(p.read_text());assert r['status']=='passed';inputs[str(p)]=sha(p)
 for path,h in r['source_pins'].items():assert sha(path)==h,path;inputs[path]=h
assert sha(HERE/'callback_cases.json')==json.loads((HERE/'callback_verification.json').read_text())['cases_sha256']
pin=json.loads((TARGET/'media_a/observer_pin.json').read_text());proof=json.loads((RUN/'component_verification.json').read_text());result=json.loads((RUN/'result.json').read_text());retired=json.loads((RUN/'disk_retirement.json').read_text());observer=json.loads((TARGET/'observer_verification.json').read_text())
assert proof['status']=='passed'and proof['actual_emulator_executed']and proof['build_id']==pin['build_id']=='SEV1-20261021-A'
assert proof['total_bytes_compared']==sum(row['bytes']for row in proof['reads'])==8445120
assert proof['result_sha256']==sha(RUN/'result.json')and proof['qmp_transcript_sha256']==sha(RUN/'qmp.jsonl')and proof['verifier_sha256']==sha(TARGET/'verify_run.py')
assert result['actual_emulator_started']and result['status']=='scenario_assertions_passed'and result['termination']=='owned_emulator_quit'and result['exit_code']==0
assert retired['deleted']and not Path(retired['path']).exists()and retired['proof_sha256']==sha(RUN/'component_verification.json')
assert observer['status']=='passed'and observer['negative_cases']==22
for group in(pin['files'],result['runtime_dependencies'],observer['source_pins']):
 for p,h in group.items():assert sha(p)==h,p;inputs[p]=h
for row in json.loads((TARGET/'media_a/archive_manifest.json').read_text()):assert sha(row['archive'])==row['sha256'];inputs[row['archive']]=row['sha256']
for row in proof['reads']:assert row['actual_guest_read_verified']and sha(row['path'])==row['sha256']==pin['expected']['sha256'];inputs[row['path']]=row['sha256']
for p in(RUN/'result.json',RUN/'qmp.jsonl',RUN/'component_verification.json',RUN/'disk_retirement.json',RUN/'completed.png',RUN/'all_outputs_stable.png',RUN/'scene_event_observer.memory.bin',TARGET/'media_a/observer_pin.json',HERE/'callback_cases.json'):inputs[str(p)]=sha(p)
files=[dict(path=str(p),bytes=p.stat().st_size,sha256=sha(p))for p in sorted(HERE.rglob('*'))if p.is_file()and not any(x in('host','cache','settings','__pycache__')for x in p.relative_to(HERE).parts)and p.suffix in('.cpp','.hpp','.py','.json','.md','.sh','.c')]
report=dict(schema=1,status='source_host_original_actual_xemu_scene_event_checkpoint',files=files,inputs=inputs,production_units=42,main_units=1,retained_widgets=73,completed_original_operations=22,stopped_original_action_prefixes=2,original_scene_instructions=2638,original_scene_compared_bytes=2261912,standalone_callback_cases=111,standalone_callback_instructions=13091,native_owner_assertions_per_font=54,native_callback_boundary_assertions=28,unique_target_output_bytes=4222560,target_compared_bytes=8445120,actual_emulator_executed=True,original_hardware_tested=False,original_ps2_runtime_observed=False,scope='Actual retained Core/Button event delivery, timers/callbacks/root gates and hooks; authored record/clock/repeat entry, stops before action136e68. No complete root pump/drawing, platform cadence, app allocator baseline, network settings journey or final1:1 claim.')
DEST.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps(dict(status='sealed',files=len(files),inputs=len(inputs))))
