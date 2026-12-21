"""Actual linked LLY1 Label layout prefix and independent state/framebuffer evidence."""
from pathlib import Path
import hashlib,json
HERE=Path(__file__).resolve().parent;NATIVE=HERE.parents[2];TARGET=NATIVE/'scene_label_layout_target';RUN=NATIVE/'xemu_test/runs/lly1_a_scene_label_layout_01';DEST=HERE/'xbox_qualification.json'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
if DEST.exists():raise FileExistsError(DEST)
host=json.loads((HERE/'verification.json').read_text());build=json.loads((TARGET/'build_report.json').read_text());image=json.loads((TARGET/'image_inspection.json').read_text());proof=json.loads((RUN/'component_verification.json').read_text());units=list(map(Path,host['production_sources']));assert len(units)==60
assert proof['status']=='passed'and proof['actual_emulator_executed']and proof['build_id']==build['build_id']=='LLY1-20261021-A'
assert proof['result_sha256']==sha(RUN/'result.json')and proof['qmp_transcript_sha256']==sha(RUN/'qmp.jsonl')
assert proof['total_bytes_compared']==13017952 and len(proof['framebuffer_reads'])==2 and sum(r['compared_pixel_bytes']for r in proof['framebuffer_reads'])==2293760
for p,h in build['source_pins'].items():assert sha(p)==h,p
pins={str(p):sha(p)for p in(Path(__file__),HERE/'verification.json',TARGET/'build_report.json',TARGET/'image_inspection.json',RUN/'component_verification.json',RUN/'result.json',RUN/'qmp.jsonl')};rows=[]
for i,p in enumerate(units):
 obj=TARGET/'objects'/f'u{i+1:02}.obj';su=obj.with_suffix('.su');frames=[]
 for line in su.read_text().splitlines():name,size,kind=line.split('\t');assert kind=='static';frames.append(dict(function=name,bytes=int(size)))
 assert max(f['bytes']for f in frames)<8192;rows.append(dict(source=str(p),source_sha256=sha(p),object=str(obj),object_sha256=sha(obj),object_bytes=obj.stat().st_size,maximum_static_frame_bytes=max(f['bytes']for f in frames)))
 for q in(p,obj,su):pins[str(q)]=sha(q)
assert image['maximum_static_frame_bytes']==3188 and image['stack_reserve']==65536
report=dict(status='passed',build_id=build['build_id'],actual_emulator_executed=True,production_units=60,main_units=1,maximum_static_frame_bytes=image['maximum_static_frame_bytes'],stack_reserve=image['stack_reserve'],source_pins=pins,objects=rows,scope=__doc__+' Executes actual first Pane166bac/1669c8 and Label154684/154988 and11 queue calls with retained source alpha0/mode0/shape1, then reaches Label154590. Full initialized table is compared. This is not all mesh/fan branches, active properties, whole menu/input, physical hardware or PS2 pixel/runtime qualification.')
DEST.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps({k:v for k,v in report.items()if k not in('source_pins','objects')}))
