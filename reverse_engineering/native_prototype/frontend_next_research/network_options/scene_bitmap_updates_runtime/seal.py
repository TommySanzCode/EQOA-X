"""Seal source packet integration, finite/raster models and independent actual BMU1 evidence."""
from pathlib import Path
import hashlib,json,sys
HERE=Path(__file__).resolve().parent;NATIVE=HERE.parents[2];TARGET=NATIVE/'scene_bitmap_updates_target';RUN=NATIVE/'xemu_test/runs/bmu1_a_scene_bitmap_updates_01';DEST=HERE/'handoff.json'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
if '--verify'in sys.argv:
 r=json.loads(DEST.read_text())
 for row in r['files']:assert sha(row['path'])==row['sha256'],row['path']
 for p,h in r['inputs'].items():assert sha(p)==h,p
 print(json.dumps(dict(status='verified',files=len(r['files']),inputs=len(r['inputs']))));raise SystemExit
if DEST.exists():raise FileExistsError(DEST)
inputs={}
for p in(HERE/'verification.json',HERE/'original_verification.json',HERE/'xbox_qualification.json'):
 r=json.loads(p.read_text());assert r['status']=='passed';inputs[str(p)]=sha(p)
 for path,h in r['source_pins'].items():assert sha(path)==h,path;inputs[path]=h
for component in('pane_frame_native','pane_mesh_native','packet_fan_render_native','primitive_paint_native','label_paint_native','bitmap_updates_native'):
 p=HERE.parent/component/'handoff.json';r=json.loads(p.read_text());inputs[str(p)]=sha(p)
 for row in r['files']:assert sha(row['path'])==row['sha256'];inputs[row['path']]=row['sha256']
 for path,h in r['inputs'].items():assert sha(path)==h,path;inputs[path]=h
pin=json.loads((TARGET/'media_a/observer_pin.json').read_text());proof=json.loads((RUN/'component_verification.json').read_text());result=json.loads((RUN/'result.json').read_text());retired=json.loads((RUN/'disk_retirement.json').read_text());observer=json.loads((TARGET/'observer_verification.json').read_text())
assert proof['status']=='passed'and proof['actual_emulator_executed']and proof['build_id']==pin['build_id']=='BMU1-20261021-A'
assert proof['total_bytes_compared']==sum(row['bytes']for row in proof['reads'])==13018400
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
for p in(RUN/'result.json',RUN/'qmp.jsonl',RUN/'component_verification.json',RUN/'disk_retirement.json',RUN/'completed.png',RUN/'all_outputs_stable.png',RUN/'scene_bitmap_updates_observer.memory.bin',TARGET/'media_a/observer_pin.json',TARGET/'media_a/archive_statistics.json'):inputs[str(p)]=sha(p)
# Preserve supplemental import-discovery helpers as well as the interpreter,
# literal ELF words and finite model already bound in the frozen source probes.
for relative in('pane_geometry_contract/source_tools.py','initial_composition_contract/source_tools.py','focus_navigation_contract/source_pin.py','focus_navigation_contract/navigation_model.py','rounded_pointer_contract/source_tools.py'):
 p=HERE.parent/relative;inputs[str(p)]=sha(p)
files=[dict(path=str(p),bytes=p.stat().st_size,sha256=sha(p))for p in sorted(HERE.rglob('*'))if p.is_file()and not any(x in('host','cache','settings','__pycache__')for x in p.relative_to(HERE).parts)and p.suffix in('.cpp','.hpp','.py','.json','.md','.sh','.c')]
report=dict(schema=1,status='source_host_models_actual_xemu_bitmap_updates_prefix_checkpoint',files=files,inputs=inputs,production_units=64,main_units=1,retained_widgets=73,constructor_events_per_font=50,queued_calls_per_font=11,original_scene_instructions=133984,original_scene_compared_bytes=2107328,initialized_table_words=16385,shared_cache_words_compared=4,font_color_words_compared=4,primitive_paint_source_cases=481,primitive_paint_source_instructions=122114,primitive_paint_compared_bytes=1142856,primitive_paint_boundary_assertions=32,bitmap_source_cases=746,bitmap_original_instructions=100969,bitmap_compared_bytes=2852704,bitmap_boundary_assertions=34,model_pixel_bytes=2293760,mesh_source_cases=400,mesh_original_instructions=2544776,mesh_compared_bytes=9731200,mesh_finite_product_checks=3669988,mesh_native_boundary_assertions=30,unique_target_output_bytes=6509200,target_compared_bytes=13018400,target_framebuffer_pixel_bytes=2293760,actual_emulator_executed=True,original_hardware_tested=False,original_ps2_runtime_observed=False,scope='Actual first Pane166bac/1669c8 completes real inherited/color/geometry/blend and nine packet calls and actual Label154684/154988 and actual Label154590/Primitive1564e4 and actual Bitmap15dbbc updates before Bitmap15dac4 boundary. All21 groups and canonical copies retained; source first Pane opacity0/mode0/shape1. Raw state/table match original instructions. Finite FPU interpretation and scalar raster/preview remain models/adaptations, not independent PS2 execution/pixels or complete menu/device lifecycle/hardware/final1:1 evidence. Initial ordinary PF backend/cache bindings are explicit fixture inputs, not original font bootstrap/full cursor-state proof. Actual100718 callback table and17f598 initial color execute separately; full152818/100228 bootstrap and renderer/cursor remain open. Actual Bitmap inherited/color/geometry/UV completes; required15dac4 drawing/upload/material/textures, nonempty glyphs, Pane modes, later services and final1:1 gates remain open.')
DEST.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps(dict(status='sealed',files=len(files),inputs=len(inputs))))
