"""Seal SHD1 source/host/original/actual-xemu evidence, preserving older checkpoints."""
from pathlib import Path
import hashlib,json,sys
HERE=Path(__file__).resolve().parent;NATIVE=HERE.parents[2];TARGET=NATIVE/'scene_draw_target';RUN=NATIVE/'xemu_test/runs/shd1_a_scene_draw_01';DEST=HERE/'handoff.json'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
if '--verify'in sys.argv:
 r=json.loads(DEST.read_text())
 for row in r['files']:assert sha(row['path'])==row['sha256'],row['path']
 for p,h in r['inputs'].items():assert sha(p)==h,p
 print(json.dumps(dict(status='verified',files=len(r['files']),inputs=len(r['inputs']))));raise SystemExit
if DEST.exists():raise FileExistsError(DEST)
inputs={}
for p in(HERE/'verification.json',HERE/'original_verification.json',HERE/'xbox_qualification.json',HERE.parent/'widget_draw_native/verification.json',HERE.parent/'widget_draw_native/boundaries_verification.json'):
 r=json.loads(p.read_text());assert r['status']=='passed';inputs[str(p)]=sha(p)
 for path,h in r['source_pins'].items():assert sha(path)==h,path;inputs[path]=h
pin=json.loads((TARGET/'media_a/observer_pin.json').read_text());proof=json.loads((RUN/'component_verification.json').read_text());result=json.loads((RUN/'result.json').read_text());retired=json.loads((RUN/'disk_retirement.json').read_text());observer=json.loads((TARGET/'observer_verification.json').read_text())
assert proof['status']=='passed'and proof['actual_emulator_executed']and proof['build_id']==pin['build_id']=='SHD1-20261021-A'
assert proof['total_bytes_compared']==sum(row['bytes']for row in proof['reads'])==7839552
assert proof['result_sha256']==sha(RUN/'result.json')and proof['qmp_transcript_sha256']==sha(RUN/'qmp.jsonl')and proof['verifier_sha256']==sha(TARGET/'verify_run.py')
assert result['actual_emulator_started']and result['status']=='scenario_assertions_passed'and result['termination']=='owned_emulator_quit'and result['exit_code']==0
assert retired['deleted']and not Path(retired['path']).exists()and retired['proof_sha256']==sha(RUN/'component_verification.json')
assert observer['status']=='passed'and observer['negative_cases']==22
for group in(pin['files'],result['runtime_dependencies'],observer['source_pins']):
 for p,h in group.items():assert sha(p)==h,p;inputs[p]=h
for row in json.loads((TARGET/'media_a/archive_manifest.json').read_text()):assert sha(row['archive'])==row['sha256'];inputs[row['archive']]=row['sha256']
for row in proof['reads']:assert row['actual_guest_read_verified']and sha(row['path'])==row['sha256']==pin['expected']['sha256'];inputs[row['path']]=row['sha256']
for p in(RUN/'result.json',RUN/'qmp.jsonl',RUN/'component_verification.json',RUN/'disk_retirement.json',RUN/'completed.png',RUN/'all_outputs_stable.png',RUN/'scene_draw_observer.memory.bin',TARGET/'media_a/observer_pin.json',TARGET/'media_a/archive_statistics.json'):inputs[str(p)]=sha(p)
files=[dict(path=str(p),bytes=p.stat().st_size,sha256=sha(p))for p in sorted(HERE.rglob('*'))if p.is_file()and not any(x in('host','cache','settings','__pycache__')for x in p.relative_to(HERE).parts)and p.suffix in('.cpp','.hpp','.py','.json','.md','.sh','.c')]
for p in(HERE.parent/'widget_draw_native/CONTRACT.md',HERE.parent/'widget_draw_native/test_boundaries.py',HERE.parent/'widget_draw_native/boundaries.cpp'):inputs[str(p)]=sha(p)
report=dict(schema=1,status='source_host_original_actual_xemu_draw_prefix_checkpoint',files=files,inputs=inputs,production_units=52,main_units=1,retained_widgets=73,constructor_events_per_font=50,original_scene_instructions=45124,original_scene_compared_bytes=1959760,draw_source_cases=912,draw_source_instructions=68203,draw_compared_bytes=25809600,native_boundary_assertions=24,unique_target_output_bytes=3919776,target_compared_bytes=7839552,actual_emulator_executed=True,original_hardware_tested=False,original_ps2_runtime_observed=False,scope='Actual retained normal frame reaches original Shell/Core/context draw prefix and stops before Core171828 GPU submission. No displayed original menu, complete startup/input, hardware/PS2 runtime or final1:1 claim. New content archives deduplicate bytes while retaining every frozen source identity.')
DEST.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps(dict(status='sealed',files=len(files),inputs=len(inputs))))
