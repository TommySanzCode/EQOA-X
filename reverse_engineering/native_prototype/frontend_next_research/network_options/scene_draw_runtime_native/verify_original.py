"""Match the retained first frame through actual context/Core/child submission."""
from pathlib import Path
import hashlib,json,struct
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
probe=json.loads((HERE/'original_probe.json').read_text());native=json.loads((HERE/'verification.json').read_text());assert native['status']=='passed';pins=dict(probe['source_pins']);pins.update(native['source_pins']);rows=[]
for p in(Path(__file__),HERE/'original_probe.json',HERE/'verification.json'):pins[str(p)]=sha(p)
for name in('JAPANESE','EUROPEAN'):
 source=BASE/'scene_event_runtime_native/host'/f'events_{name}.bin';seed=source.read_bytes();h0=struct.unpack_from('<16I',seed);used=h0[6];initial=seed[68:68+3068]+bytes(12)+seed[68+3068:68+3068+used]
 reference=HERE/f'probe_{name}.bin';want=reference.read_bytes();p=HERE/'host'/f'draw_{name}.bin';b=p.read_bytes();h=struct.unpack_from('<8I',b);assert h==(0x31444853,1,h0[2],h0[3],used,73,50,2)
 stride=48+3080+used;before=b[32:32+stride];after=b[32+stride:32+2*stride];assert len(b)==32+2*stride
 assert struct.unpack_from('<12I',before)==(0,0,0,0,0,0,0,0,0,used,0,0)
 assert before[48:]==initial,'Native scene differs from original probe input'
 if after[48:]!=want:
  raise AssertionError(dict(font=name,first_byte=next(i for i,(a,c)in enumerate(zip(after[48:],want))if a!=c)))
 assert struct.unpack_from('<12I',after)==(9,0x171828,5,0x14f3d0,5,0x14fcfc,0,0,50,used,5,0x171828)
 row=next(r for r in probe['results']if r['font']==name);assert row['error']is None and row['stops']==['0x171828']and row['final_queue_count']==0 and row['final_world_sha256']==sha(reference)
 for q in(source,reference,p):pins[str(q)]=sha(q)
 rows.append(dict(font=name,original_instructions=row['original_instructions'],compared_prefix_bytes=len(want),initial_queue_count=50,final_queue_count=0,stopped_before='0x171828',normal_frame_entry='0x14c778'))
assert all(sha(p)==h for p,h in pins.items())
report=dict(status='passed',results=rows,original_instructions=sum(r['original_instructions']for r in rows),compared_prefix_bytes=sum(r['compared_prefix_bytes']for r in rows),source_pins=pins,scope=__doc__+' Complete class/global/arena comparison with raw original instructions. GPU submission remains unimplemented and explicit; no complete menu, hardware or PS2 runtime claim.')
(HERE/'original_verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps({k:v for k,v in report.items()if k!='source_pins'}))
