"""Freeze actual SUP1 update-prefix evidence and its new dependencies."""
from pathlib import Path
import hashlib,json,sys
HERE=Path(__file__).resolve().parent;NATIVE=HERE.parents[2];TARGET=NATIVE/'scene_update_target';RUN=NATIVE/'xemu_test/runs/sup1_a_scene_updates_01';DEST=HERE/'handoff.json';UPDATES=HERE.parent/'widget_updates_native'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
if '--verify'in sys.argv:
 r=json.loads(DEST.read_text())
 for row in r['files']:assert sha(row['path'])==row['sha256'],row['path']
 for p,h in r['inputs'].items():assert sha(p)==h,p
 print(json.dumps(dict(status='verified',files=len(r['files']),inputs=len(r['inputs']))));raise SystemExit
if DEST.exists():raise FileExistsError(DEST)
inputs={}
def retain(p):inputs[str(p)]=sha(p)
for p in[UPDATES/'verification.json',UPDATES/'boundaries_verification.json',UPDATES/'xbox_compile.json',HERE/'verification.json',HERE/'original_verification.json',HERE/'owner_verification.json']:
 r=json.loads(p.read_text());assert r['status']in('passed','compiled')
 for path,h in r['source_pins'].items():assert sha(path)==h,path;inputs[path]=h
 retain(p)
assert sha(UPDATES/'actual.bin')==sha(UPDATES/'expected.bin')
assert sha(UPDATES/'inputs.bin')==json.loads((UPDATES/'verification.json').read_text())['fixture_sha256']
for name in('actual.bin','expected.bin','inputs.bin','update.obj','update.su'):retain(UPDATES/name)
for p in(TARGET/'build_report.json',TARGET/'media_a/observer_pin.json'):
 r=json.loads(p.read_text())
 for path,h in r.get('source_pins',r.get('files',{})).items():assert sha(path)==h,path;inputs[path]=h
 retain(p)
for row in json.loads((TARGET/'media_a/archive_manifest.json').read_text()):assert sha(row['source'])==sha(row['archive'])==row['sha256'];retain(row['archive'])
retain(TARGET/'media_a/archive_manifest.json')
proof=json.loads((RUN/'component_verification.json').read_text());assert proof['status']=='passed'and proof['actual_emulator_executed']is True
assert sha(RUN/'result.json')==proof['result_sha256']and sha(RUN/'qmp.jsonl')==proof['qmp_transcript_sha256']and sha(TARGET/'verify_run.py')==proof['verifier_sha256']
assert proof['unique_output_bytes']==4501552 and sum(row['bytes']for row in proof['reads'])==proof['total_bytes_compared']==9003104
for row in proof['reads']:assert sha(row['path'])==row['sha256'];retain(row['path'])
for name in('component_verification.json','result.json','qmp.jsonl','completed.png','all_outputs_stable.png','disk_retirement.json'):retain(RUN/name)
for name in('observer_verification.json','dependencies.json','image_inspection.json'):retain(TARGET/name)
for p in(UPDATES/'xbox_qualification.json',HERE/'xbox_qualification.json',HERE/'core_transition_linked_qualification.json'):
 r=json.loads(p.read_text());assert r['status']=='compiled_and_linked'
 for row in r['objects']:
  assert sha(row['source'])==row['source_sha256']and sha(row['object'])==row['object_sha256']and sha(row['stack'])==row['stack_sha256'];retain(row['object']);retain(row['stack'])
 retain(p)
files=[dict(path=str(p),bytes=p.stat().st_size,sha256=sha(p))for folder in(UPDATES,HERE)for p in sorted(folder.iterdir())if p.is_file()and p.suffix in('.cpp','.hpp','.py','.md','.sh')]
r=dict(schema=1,status='source_host_actual_xemu_scene_update_prefix_checkpoint',files=files,inputs=inputs,update_source_cases=780,update_original_instructions=58910,update_compared_bytes=1953120,native_boundary_assertions=29,retained_owner_assertions=28,integrated_prefix_instructions=738,integrated_prefix_compared_bytes=1959736,seeded_transition_instructions=22340,seeded_transition_compared_bytes=566912,actual_emulator_executed=True,xemu_unique_bytes=4501552,xemu_total_compared_bytes=9003104,maximum_static_frame_bytes=3188,original_hardware_observed=False,original_ps2_runtime_observed=False,scope='Actual retained first-frame Core/Composite prefix and seeded Core transitions. Stops at root draw14f3d0; no normal event/render/input/connection/gameplay or final1:1 claim.')
DEST.write_text(json.dumps(r,indent=2)+'\n',encoding='utf-8');print(json.dumps(dict(status='sealed',files=len(files),inputs=len(inputs))))
