"""Freeze source/host/actual SFA1 visibility evidence without replacing BPR1."""
from pathlib import Path
import hashlib,json,sys
HERE=Path(__file__).resolve().parent;NATIVE=HERE.parents[2];TARGET=NATIVE/'scene_frame_target';RUN=NATIVE/'xemu_test/runs/sfa1_a_scene_activation_01';DEST=HERE/'handoff.json';FRAME=HERE.parent/'widget_frame_native'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
if '--verify'in sys.argv:
 report=json.loads(DEST.read_text())
 for row in report['files']:assert sha(row['path'])==row['sha256'],row['path']
 for p,h in report['inputs'].items():assert sha(p)==h,p
 print(json.dumps(dict(status='verified',files=len(report['files']),inputs=len(report['inputs']))));raise SystemExit
if DEST.exists():raise FileExistsError(DEST)
inputs={}
def retain(p):inputs[str(p)]=sha(p)
for p in[FRAME/'verification.json',FRAME/'boundaries_verification.json',HERE/'verification.json',HERE/'activation_verification.json',HERE/'owner_verification.json']:
 report=json.loads(p.read_text());assert report['status']=='passed'
 for path,h in report['source_pins'].items():assert sha(path)==h,path;inputs[path]=h
 retain(p)
assert sha(FRAME/'actual.bin')==sha(FRAME/'expected.bin')
assert sha(FRAME/'inputs.bin')==json.loads((FRAME/'verification.json').read_text())['fixture_sha256']
for name in('actual.bin','expected.bin','inputs.bin'):retain(FRAME/name)
for p in(TARGET/'build_report.json',TARGET/'media_a/observer_pin.json'):
 report=json.loads(p.read_text())
 for path,h in report.get('source_pins',report.get('files',{})).items():assert sha(path)==h,path;inputs[path]=h
 retain(p)
for row in json.loads((TARGET/'media_a/archive_manifest.json').read_text()):assert sha(row['source'])==sha(row['archive'])==row['sha256'];retain(row['archive'])
retain(TARGET/'media_a/archive_manifest.json')
proof=json.loads((RUN/'component_verification_v2.json').read_text());assert proof['status']=='passed'and proof['actual_emulator_executed']is True
assert sha(RUN/'result.json')==proof['result_sha256']and sha(RUN/'qmp.jsonl')==proof['qmp_transcript_sha256']and sha(TARGET/'verify_run_v2.py')==proof['verifier_sha256']
assert proof['unique_output_bytes']==15678336 and sum(row['bytes']for row in proof['reads'])==proof['total_bytes_compared']==31356672
for row in proof['reads']:assert sha(row['path'])==row['sha256'];retain(row['path'])
for name in('component_verification.json','component_verification_v2.json','result.json','qmp.jsonl','completed.png','all_outputs_stable.png','disk_retirement.json'):retain(RUN/name)
for name in('observer_verification.json','dependencies.json','image_inspection.json','verify_run_v2.py'):retain(TARGET/name)
for folder in(FRAME,HERE):
 p=folder/'xbox_qualification.json';q=json.loads(p.read_text());assert q['status']=='compiled_and_linked'
 for row in q['objects']:
  assert sha(row['source'])==row['source_sha256']and sha(row['object'])==row['object_sha256']and sha(row['stack'])==row['stack_sha256'];retain(row['object']);retain(row['stack'])
 retain(p)
files=[dict(path=str(p),bytes=p.stat().st_size,sha256=sha(p))for folder in(FRAME,HERE)for p in sorted(folder.iterdir())if p.is_file()and p.suffix in('.cpp','.hpp','.py','.md')]
report=dict(schema=1,status='source_host_actual_xemu_scene_activation_checkpoint',files=files,inputs=inputs,frame_source_cases=323,frame_original_instructions=28371,frame_compared_bytes=9600852,native_boundary_assertions=36,retained_owner_assertions=21,activation_original_transitions=14,activation_original_instructions=880,activation_compared_bytes=13718152,actual_emulator_executed=True,xemu_unique_bytes=15678336,xemu_total_compared_bytes=31356672,maximum_static_frame_bytes=3188,original_hardware_observed=False,original_ps2_runtime_observed=False,scope='Actual retained screen visibility/refresh/FIFO only. Dispatcher virtual services are separate source fixtures; normal method14d89c and drawing/input/profile/network/login remain explicit gaps.')
DEST.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8');print(json.dumps(dict(status='sealed',files=len(files),inputs=len(inputs))))
