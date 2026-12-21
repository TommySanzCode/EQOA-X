"""Seal complete retained first-frame integration and independent actual BTX1 evidence."""
from pathlib import Path
import hashlib,json,sys
HERE=Path(__file__).resolve().parent;NATIVE=HERE.parents[2];TARGET=NATIVE/'scene_bitmap_textures_target';RUN=NATIVE/'xemu_test/runs/btx1_a_scene_bitmap_textures_01';DEST=HERE/'handoff.json'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
if '--verify'in sys.argv:
 r=json.loads(DEST.read_text())
 for row in r['files']:assert sha(row['path'])==row['sha256'],row['path']
 for p,h in r['inputs'].items():assert sha(p)==h,p
 print(dict(status='verified',files=len(r['files']),inputs=len(r['inputs'])));raise SystemExit
assert not DEST.exists();inputs={}
for p in(HERE/'verification.json',HERE/'original_verification.json',HERE/'xbox_qualification.json'):
 r=json.loads(p.read_text());assert r['status']=='passed';inputs[str(p)]=sha(p)
 for path,h in r['source_pins'].items():assert sha(path)==h,path;inputs[path]=h
for component in('scene_bitmap_updates_runtime','bitmap_draw_native','bitmap_upload_native','packet_texture_render_native'):
 p=HERE.parent/component/'handoff.json';r=json.loads(p.read_text());inputs[str(p)]=sha(p)
 for row in r['files']:assert sha(row['path'])==row['sha256'];inputs[row['path']]=row['sha256']
 for path,h in r['inputs'].items():assert sha(path)==h,path;inputs[path]=h
pin=json.loads((TARGET/'media_a/observer_pin.json').read_text());proof=json.loads((RUN/'component_verification.json').read_text());result=json.loads((RUN/'result.json').read_text());retired=json.loads((RUN/'disk_retirement.json').read_text());observer=json.loads((TARGET/'observer_verification.json').read_text())
assert proof['status']=='passed'and proof['actual_emulator_executed']and proof['build_id']==pin['build_id']=='BTX1-20261021-A'
assert proof['total_bytes_compared']==sum(row['bytes']for row in proof['reads'])==30320224
assert proof['result_sha256']==sha(RUN/'result.json')and proof['qmp_transcript_sha256']==sha(RUN/'qmp.jsonl')and proof['verifier_sha256']==sha(TARGET/'verify_run.py')
assert result['actual_emulator_started']and result['status']=='scenario_assertions_passed'and result['termination']=='owned_emulator_quit'and result['exit_code']==0
assert retired['deleted']and not Path(retired['path']).exists()and retired['proof_sha256']==sha(RUN/'component_verification.json')
assert observer['status']=='passed'and observer['negative_cases']==22
for group in(pin['files'],result['runtime_dependencies'],observer['source_pins']):
 for p,h in group.items():assert sha(p)==h,p;inputs[p]=h
for row in json.loads((TARGET/'media_a/archive_manifest.json').read_text()):assert sha(row['archive'])==row['sha256'];inputs[row['archive']]=row['sha256']
for row in proof['reads']:assert row['actual_guest_read_verified']and sha(row['path'])==row['sha256']==pin['expected']['sha256'];inputs[row['path']]=row['sha256']
assert sum(row['compared_pixel_bytes']for row in proof['framebuffer_reads'])==2293760
for row in proof['framebuffer_reads']:assert row['actual_guest_read_verified']and sha(row['path'])==row['sha256'];inputs[row['path']]=row['sha256']
for p in(RUN/'result.json',RUN/'qmp.jsonl',RUN/'component_verification.json',RUN/'disk_retirement.json',RUN/'completed.png',RUN/'all_outputs_stable.png',RUN/'scene_bitmap_textures_observer.memory.bin',TARGET/'media_a/observer_pin.json',TARGET/'media_a/archive_statistics.json'):inputs[str(p)]=sha(p)
files=[dict(path=str(p),bytes=p.stat().st_size,sha256=sha(p))for p in sorted(HERE.rglob('*'))if p.is_file()and not any(x in('host','cache','settings','__pycache__')for x in p.relative_to(HERE).parts)and p.suffix in('.cpp','.hpp','.py','.json','.md','.sh','.c')]
report=dict(schema=1,status='source_host_models_actual_xemu_complete_initial_frame_checkpoint',files=files,inputs=inputs,production_units=67,main_units=1,retained_widgets=73,constructor_events_per_font=50,queued_calls_per_font=25,original_scene_instructions=224428,original_scene_compared_bytes=2107328,completed_initial_frames=2,texture_uploads_per_font=2,texture_uploaded_pixels_per_font=800,resident_texture_words_per_font=400,unique_target_output_bytes=15160112,target_compared_bytes=30320224,target_framebuffer_pixel_bytes=2293760,actual_emulator_executed=True,original_hardware_tested=False,original_ps2_runtime_observed=False,scope='Original14c778 returns normally for the initial constructed scene in both font collections. Real15dac4 draw/15e030/15e110 upload headers and declared immutable image spans consumed, full live texture memory/residency checked. Original opacity0 and initially empty Label bodies preserved. GS context/residency, ordinary PF backend/cache/bootstrap bindings and scalar raster remain explicit models/adaptations. Complete application/device/input/queue lifetime, later nonempty text, interactive Network Settings, physical hardware, independent PS2 rendering and final1:1 remain open.')
DEST.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n');print(dict(status='sealed',files=len(files),inputs=len(inputs)))
