"""Original retained Bitmap update prefix, shared cache and uniform color; modeled pixels separate."""
from pathlib import Path
import hashlib,json,re,struct
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
probe=json.loads((HERE/'original_probe.json').read_text());native=json.loads((HERE/'verification.json').read_text());assert native['status']=='passed';pins=dict(probe['source_pins']);pins.update(native['source_pins']);rows=[]
for p in(Path(__file__),HERE/'original_probe.json',HERE/'verification.json'):pins[str(p)]=sha(p)
for component,names in(('label_layout_lifecycle_contract',('verification.json','dispatch_verification.json','boundaries_verification.json')),('bitmap_updates_native',('verification.json','boundaries_verification.json')),('primitive_paint_native',('verification.json',)),('label_paint_native',('verification.json','boundaries_verification.json')),('pane_mesh_native',('verification.json','product_verification.json','boundaries_verification.json')),('packet_fan_render_native',('verification.json','fan_verification.json','boundaries_verification.json'))):
 for name in names:
  q=BASE/component/name;r=json.loads(q.read_text());assert r['status']=='passed';pins[str(q)]=sha(q)
  for p,h in r['source_pins'].items():assert sha(p)==h,p;pins[p]=h
table=b''.join(struct.pack('<I',int(v,16))for v in re.findall(r'0x([0-9a-fA-F]{8})',(BASE/'core_resources_native/original_table.inc').read_text()));assert len(table)==65540
for name in('JAPANESE','EUROPEAN'):
 source=BASE/'scene_event_runtime_native/host'/f'events_{name}.bin';seed=source.read_bytes();h0=struct.unpack_from('<16I',seed);used=h0[6];row=next(r for r in probe['results']if r['font']==name)
 initial_cache=struct.pack('<4I',*row['initial_cache'])
 initial=seed[68:68+3068]+bytes(12)+seed[68+3068:68+3068+used]+struct.pack('<4I',0x6000000,0x6000010,0x6000010,511)+struct.pack('<I',0x70000000)+bytes(8188)+table+struct.pack('<I',1)+initial_cache+struct.pack('<4f',1,1,1,1)
 reference=HERE/f'probe_{name}.bin';want=reference.read_bytes();p=HERE/'host'/f'bitmap_{name}.bin';b=p.read_bytes();assert struct.unpack_from('<8I',b)==(0x31554d42,1,h0[2],h0[3],used,73,50,2)
 stride=48+len(initial);assert stride==1053712;before=b[32:32+stride];after=b[32+stride:32+2*stride];assert len(b)==32+2*stride+32+16+32+24+32+32+16+32+48+1146880==3254600
 assert struct.unpack_from('<12I',before)==(0,0,0,0,0,0,0,0,0,used,0,0)
 assert before[48:]==initial,'Native initial world/queue/table/cache differs from source input'
 if after[48:]!=want:raise AssertionError(('Raw original state prefix differs',name,next(i for i,(x,y)in enumerate(zip(after[48:],want))if x!=y)))
 assert struct.unpack_from('<12I',after)==(5,0x15dac4,5,0x15dac4,5,0x14fcfc,0,0,50,used,5,0x150054)
 at=32+2*stride;assert struct.unpack_from('<8I',b,at)==(0,0,8,0,0,16,0,15);at+=32
 assert struct.unpack_from('<4I',b,at)==(0,0,3,0);at+=16
 assert struct.unpack_from('<8I',b,at)==(0,0,13,0,0,0,0,0);at+=32
 assert struct.unpack_from('<6I',b,at)==(0,0,112,210,4496,0);at+=24
 assert struct.unpack_from('<8I',b,at)==(0,0,1,1,0,0x154684,0x40082f0,0);at+=32
 assert struct.unpack_from('<8I',b,at)==(0,0,3,0,0,0,1,0);at+=32
 assert struct.unpack_from('<4I',b,at)==(1,1,0,0x1005a0);at+=16
 assert struct.unpack_from('<8I',b,at)==(0,0,1,16,8,8,0,0);at+=32
 rendered=struct.unpack_from('<12I',b,at);assert rendered==(0,0,11,24,675,278,272,286720,0,0x6c00,0x7200,0x909090),rendered;at+=48
 pixels=b[at:];expected=bytearray()
 for y in range(448):v=(((96*448-64*y)//448)*110)//128;expected+=bytes((v,v,v,110))*640
 assert pixels==expected,'Declared scalar model differs'
 assert row['error']is None and row['stops']==['0x15dac4']and row['queued_calls']==11 and row['final_queue_count']==0 and row['final_world_sha256']==sha(reference)
 assert row['initial_cache'][:2]==[0x3f2e147a]*2 and row['final_cache']==[0x3dcccccc,0x3dcccccc,0,0]
 for q in(source,reference,p):pins[str(q)]=sha(q)
 rows.append(dict(font=name,original_instructions=row['original_instructions'],compared_prefix_bytes=len(want),shared_cache_words_compared=4,font_color_words_compared=4,model_pixel_bytes=len(pixels),model_pixel_sha256=hashlib.sha256(pixels).hexdigest(),queued_calls=11,stopped_before='0x15dac4'))
assert all(sha(p)==h for p,h in pins.items())
report=dict(status='passed',results=rows,original_instructions=sum(r['original_instructions']for r in rows),compared_prefix_bytes=sum(r['compared_prefix_bytes']for r in rows),model_pixel_bytes=sum(r['model_pixel_bytes']for r in rows),source_pins=pins,scope=__doc__+' Actual first Label completes real154590/1564e4/Core paint, configured100548/17f598 color and1005a0 empty return and actual15dbbc inherited/color/geometry/UV before Bitmap15dac4. Font callback100718 table and initial17f598(128...) are executed source evidence, while full152818/100228 bootstrap remains open. Initial cache/ordinary PF backend bindings are explicit fixture inputs; full bootstrap/font renderer/cursor state, original device cadence, complete menu/hardware/PS2 runtime remain unverified.')
(HERE/'original_verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps({k:v for k,v in report.items()if k!='source_pins'}))
