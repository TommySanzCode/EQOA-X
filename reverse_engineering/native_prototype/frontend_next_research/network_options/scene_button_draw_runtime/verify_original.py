"""Original full-state prefix through Button drawing and separately model-derived pixels."""
from pathlib import Path
import hashlib,json,struct
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
probe=json.loads((HERE/'original_probe.json').read_text());native=json.loads((HERE/'verification.json').read_text());assert native['status']=='passed';pins=dict(probe['source_pins']);pins.update(native['source_pins']);rows=[]
for p in(Path(__file__),HERE/'original_probe.json',HERE/'verification.json',BASE/'packet_render_native/verification.json'):pins[str(p)]=sha(p)
for p,h in json.loads((BASE/'packet_render_native/verification.json').read_text())['source_pins'].items():assert sha(p)==h,p;pins[p]=h
for component in('primitive_updates_native','button_draw_native'):
 for name in('verification.json','boundaries_verification.json'):
  q=BASE/component/name;r=json.loads(q.read_text());assert r['status']=='passed';pins[str(q)]=sha(q)
  for p,h in r['source_pins'].items():assert sha(p)==h,p;pins[p]=h
for name in('JAPANESE','EUROPEAN'):
 source=BASE/'scene_event_runtime_native/host'/f'events_{name}.bin';seed=source.read_bytes();h0=struct.unpack_from('<16I',seed);used=h0[6]
 initial=seed[68:68+3068]+bytes(12)+seed[68+3068:68+3068+used]+struct.pack('<4I',0x6000000,0x6000010,0x6000010,511)+struct.pack('<I',0x70000000)+bytes(8188)
 reference=HERE/f'probe_{name}.bin';want=reference.read_bytes();p=HERE/'host'/f'button_{name}.bin';b=p.read_bytes();h=struct.unpack_from('<8I',b);assert h==(0x31524442,1,h0[2],h0[3],used,73,50,2)
 stride=48+len(initial);before=b[32:32+stride];after=b[32+stride:32+2*stride];assert len(b)==32+2*stride+32+16+48+1146880==3123280
 assert struct.unpack_from('<12I',before)==(0,0,0,0,0,0,0,0,0,used,0,0)
 assert before[48:]==initial,'Native initial world/queue differs from original probe input'
 if after[48:]!=want:raise AssertionError(('Raw original state prefix differs',name,next(i for i,(x,y)in enumerate(zip(after[48:],want))if x!=y)))
 assert struct.unpack_from('<12I',after)==(5,0x166bac,5,0x166bac,5,0x14fcfc,0,0,50,used,5,0x150054),struct.unpack_from('<12I',after)
 assert struct.unpack_from('<8I',b,32+2*stride)==(0,0,5,0,0,16,0,15),'Reached dirty update did not complete actual five services'
 assert struct.unpack_from('<4I',b,32+2*stride+32)==(4,0x14c778,1,0),'Parent did not complete before actual child boundary'
 rendered=struct.unpack_from('<12I',b,32+2*stride+48);assert rendered==(0,0,2,3,30,10,8,286720,0,0x6c00,0x7200,0x6e202020),rendered
 pixels=b[32+2*stride+48+48:];expected=bytearray()
 for y in range(448):
  v=(((96*448-64*y)//448)*110)//128;expected+=bytes((v,v,v,110))*640
 assert pixels==expected,'Declared rational raster model differs'
 row=next(r for r in probe['results']if r['font']==name);assert row['error']is None and row['stops']==['0x166bac']and row['queued_calls']==2 and row['final_queue_count']==0 and row['final_world_sha256']==sha(reference)
 for q in(source,reference,p):pins[str(q)]=sha(q)
 rows.append(dict(font=name,original_instructions=row['original_instructions'],compared_prefix_bytes=len(want),model_pixel_bytes=len(pixels),model_pixel_sha256=hashlib.sha256(pixels).hexdigest(),queued_calls=2,stopped_before='0x166bac'))
assert all(sha(p)==h for p,h in pins.items())
report=dict(status='passed',results=rows,original_instructions=sum(r['original_instructions']for r in rows),compared_prefix_bytes=sum(r['compared_prefix_bytes']for r in rows),model_pixel_bytes=sum(r['model_pixel_bytes']for r in rows),source_pins=pins,scope=__doc__+' First Button is inactive. Real Core alternate includes actual live visibility propagation, bank flip and callback behavior. Its child14c778 reaches unsupported Pane166bac. Raw probe adds only aligned-endpoint LDL/LDR/SDL/SDR forms with checked addresses, no successful external substitution. No active property/complete menu/hardware/PS2 pixel claim.')
(HERE/'original_verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps({k:v for k,v in report.items()if k!='source_pins'}))
