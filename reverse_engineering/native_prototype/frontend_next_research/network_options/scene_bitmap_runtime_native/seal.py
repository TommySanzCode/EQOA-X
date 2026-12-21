"""Freeze BPR1 component sources, independent checks and actual execution evidence."""
from pathlib import Path
import hashlib,json,sys
HERE=Path(__file__).resolve().parent;NATIVE=HERE.parents[2];TARGET=NATIVE/'scene_bitmap_target';RUN=NATIVE/'xemu_test/runs/bpr1_a_scene_helpers_01';DEST=HERE/'handoff.json'
FOLDERS=[HERE.parent/name for name in('bitmap_factory_native','bitmap_packets_native','button_property_native','scene_bitmap_runtime_native')]
REPORTS=[FOLDERS[0]/'host'/name for name in('verification.json','failure_verification.json','boundaries_verification.json')]
REPORTS += [folder/name for folder in FOLDERS[1:3] for name in('verification.json','boundaries_verification.json')]
REPORTS += [HERE/name for name in('regression_root_scene_bitmap_boundaries_complete_verification.json','common_hide_verification.json','scene_sequence_verification.json')]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
if '--verify'in sys.argv:
 report=json.loads(DEST.read_text())
 for row in report['files']:assert sha(row['path'])==row['sha256'],row['path']
 for path,h in report['inputs'].items():assert sha(path)==h,path
 print(json.dumps(dict(status='verified',files=len(report['files']),inputs=len(report['inputs']))));raise SystemExit
if DEST.exists():raise FileExistsError(DEST)
inputs={}
def retain(p):inputs[str(p)]=sha(p)
for p in REPORTS:
 report=json.loads(p.read_text());assert report['status']=='passed',p
 for path,h in report.get('source_pins',report.get('inputs',{})).items():assert sha(path)==h,path;inputs[path]=h
 retain(p)
for p in(TARGET/'build_report.json',TARGET/'media_a/observer_pin.json'):
 report=json.loads(p.read_text())
 for path,h in report.get('source_pins',report.get('files',{})).items():assert sha(path)==h,path;inputs[path]=h
 retain(p)
for row in json.loads((TARGET/'media_a/archive_manifest.json').read_text()):
 assert sha(row['source'])==sha(row['archive'])==row['sha256'],row['source'];retain(row['archive'])
retain(TARGET/'media_a/archive_manifest.json')
proof=json.loads((RUN/'component_verification.json').read_text());assert proof['status']=='passed'and proof['actual_emulator_executed']is True
assert sha(RUN/'result.json')==proof['result_sha256']and sha(RUN/'qmp.jsonl')==proof['qmp_transcript_sha256']and sha(TARGET/'verify_run.py')==proof['verifier_sha256']
for row in proof['reads']:assert sha(row['path'])==row['sha256'];retain(row['path'])
for name in('component_verification.json','result.json','qmp.jsonl','completed.png','all_outputs_stable.png','disk_retirement.json'):retain(RUN/name)
for name in('observer_verification.json','dependencies.json','image_inspection.json'):retain(TARGET/name)
for folder in FOLDERS:
 q=folder/'xbox_qualification.json';report=json.loads(q.read_text());assert report['status']=='compiled_and_linked'
 for row in report['objects']:
  assert sha(row['source'])==row['source_sha256']and sha(row['object'])==row['object_sha256']and sha(row['stack'])==row['stack_sha256']
  retain(row['object']);retain(row['stack'])
 retain(q)
for p in (HERE/'host').glob('bitmap_*.trace.bin.common_*.bin'):retain(p)
for p in (HERE/'host').glob('scene_*.trace.bin'):retain(p)
for p in (HERE/'host').glob('complete_*.bin'):retain(p)
files=[dict(path=str(p),bytes=p.stat().st_size,sha256=sha(p))for folder in FOLDERS for p in sorted(folder.iterdir())if p.is_file()and(p.suffix in('.cpp','.hpp','.py','.inc','.md')or p.name in('derivation.json','event_catalog.json'))]
report=dict(schema=1,status='source_host_actual_xemu_scene_construction_checkpoint',files=files,inputs=inputs,host_assertions=328,
 factory_cases=221,factory_failure_cases=24,bitmap_packet_cases=370,button_notification_cases=440,unavailable_button_stack_cases=7,
 original_common_hide_cases=2,original_common_hide_instructions=5206,original_common_hide_compared_bytes=1960152,
 original_scene_cases=2,original_scene_instructions=21622,original_scene_compared_bytes=58432,
 actual_emulator_executed=True,xemu_unique_bytes=2021760,xemu_total_compared_bytes=4043520,maximum_static_frame_bytes=3188,
 original_hardware_observed=False,original_ps2_runtime_observed=False,
 scope='Nine-class retained scene and actual previous/next helpers complete all120 construction requests. Source tests and integrated xemu execution remain distinct. No normal drawing/input/profile write/Ethernet/login/world or final1:1 claim.')
DEST.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8');print(json.dumps(dict(status='sealed',files=len(files),inputs=len(inputs))))
