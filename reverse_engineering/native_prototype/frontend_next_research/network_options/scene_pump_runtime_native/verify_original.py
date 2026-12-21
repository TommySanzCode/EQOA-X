"""Complete retained original first-frame prefix versus native canonical pumping."""
from pathlib import Path
import hashlib,json,struct
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
probe=json.loads((HERE/'original_probe.json').read_text());native=json.loads((HERE/'verification.json').read_text());assert native['status']=='passed';pins=dict(probe['source_pins']);pins.update(native['source_pins']);rows=[]
for p in(Path(__file__),HERE/'original_probe.json',HERE/'verification.json'):pins[str(p)]=sha(p)
for name in('JAPANESE','EUROPEAN'):
 source=BASE/'scene_event_runtime_native/host'/f'events_{name}.bin';seed=source.read_bytes();h0=struct.unpack_from('<16I',seed);used=h0[6];initial=seed[68:68+3068+used];reference=HERE/f'probe_{name}.bin';want=reference.read_bytes();p=HERE/'host'/f'pump_{name}.bin';b=p.read_bytes();h=struct.unpack_from('<8I',b);assert h==(0x31504d50,1,h0[2],h0[3],used,73,50,2)
 stride=40+3068+used;before=b[32:32+stride];after=b[32+stride:32+2*stride];assert len(b)==32+2*stride;assert struct.unpack_from('<10I',before)==(0,0,0,0,0,0,0,0,0,used)
 assert before[40:]==initial,'Native scene differs from original probe input';assert after[40:]==want,'Original normal frame prefix differs'
 assert struct.unpack_from('<10I',after)==(9,0x14fcfc,5,0x14f3d0,5,0x14fcfc,0,0,50,used)
 row=next(r for r in probe['results']if r['font']==name);assert row['error']is None and row['stops']==['0x14fcfc']and row['final_queue_count']==0 and row['original_instructions']==22443 and row['final_world_sha256']==sha(reference)
 for q in(source,reference,p):pins[str(q)]=sha(q)
 rows.append(dict(font=name,original_instructions=row['original_instructions'],compared_prefix_bytes=len(want),initial_queue_count=50,final_queue_count=0,stopped_before='0x14fcfc',normal_frame_entry='0x14c778'))
assert all(sha(p)==h for p,h in pins.items())
report=dict(status='passed',results=rows,original_instructions=sum(r['original_instructions']for r in rows),compared_prefix_bytes=sum(r['compared_prefix_bytes']for r in rows),source_pins=pins,scope=__doc__+' Actual constructor inputs match the frozen probe, which executes raw original integer instructions without successful external-service substitution. Full class/global/arena bytes compared. The complete frame stops before Shell drawing; pointer leaf routing and application callback bodies remain separate missing services. No PS2 execution or platform timing claim.')
(HERE/'original_verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps({k:v for k,v in report.items()if k!='source_pins'}))
