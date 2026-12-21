"""Actual BTX1 first-frame execution, complete texture observations and owned exit."""
from pathlib import Path
import hashlib,json,tomllib
HERE=Path(__file__).resolve().parent;NATIVE=HERE.parents[2];TARGET=NATIVE/'scene_bitmap_textures_target';RUN=NATIVE/'xemu_test/runs/btx1_a_scene_bitmap_textures_01';DEST=HERE/'xbox_qualification.json'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
if DEST.exists():raise FileExistsError(DEST)
host=json.loads((HERE/'verification.json').read_text());build=json.loads((TARGET/'build_report.json').read_text());image=json.loads((TARGET/'image_inspection.json').read_text());proof=json.loads((RUN/'component_verification.json').read_text());units=list(map(Path,host['production_sources']));assert len(units)==67
assert proof['status']=='passed'and proof['actual_emulator_executed']and proof['build_id']==build['build_id']=='BTX1-20261021-A'
assert proof['result_sha256']==sha(RUN/'result.json')and proof['qmp_transcript_sha256']==sha(RUN/'qmp.jsonl')
assert proof['total_bytes_compared']==30320224 and len(proof['framebuffer_reads'])==2 and sum(r['compared_pixel_bytes']for r in proof['framebuffer_reads'])==2293760
assert tomllib.loads((RUN/'xemu.toml').read_text())['sys']['mem_limit']=='64'
for p,h in build['source_pins'].items():assert sha(p)==h,p
pins={str(p):sha(p)for p in(Path(__file__),HERE/'verification.json',TARGET/'build_report.json',TARGET/'image_inspection.json',RUN/'component_verification.json',RUN/'result.json',RUN/'qmp.jsonl',RUN/'xemu.toml')};rows=[]
for i,p in enumerate(units):
 obj=TARGET/'objects'/f'u{i+1:02}.obj';su=obj.with_suffix('.su');frames=[]
 for line in su.read_text().splitlines():name,size,kind=line.split('\t');assert kind=='static';frames.append(dict(function=name,bytes=int(size)))
 assert max(f['bytes']for f in frames)<8192;rows.append(dict(source=str(p),source_sha256=sha(p),object=str(obj),object_sha256=sha(obj),object_bytes=obj.stat().st_size,maximum_static_frame_bytes=max(f['bytes']for f in frames)))
 for q in(p,obj,su):pins[str(q)]=sha(q)
assert image['maximum_static_frame_bytes']<8192 and image['stack_reserve']==65536
report=dict(status='passed',build_id=build['build_id'],actual_emulator_executed=True,emulated_memory_mb=64,production_units=67,main_units=1,maximum_static_frame_bytes=image['maximum_static_frame_bytes'],stack_reserve=image['stack_reserve'],source_pins=pins,objects=rows,scope=__doc__+' Original14c778 returns normally for both initial constructed scenes;25 queue calls,2 actual20x20 texture uploads per font. Original opacity0 and empty text returns retained. All live4MiB texture bytes and128KiB residency per font checked on target. Reached paths only; no full interactive menu, PS2 pixel/runtime or physical Xbox qualification.')
DEST.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n');print({k:v for k,v in report.items()if k not in('source_pins','objects')})
