"""Independent rectangle coverage for fan anchor, duplicate prefix and tag continuity.

Coverage/rounding remain the inherited scalar model, not original GS pixels.
The original Core/context regression is also run by the imported test harness.
"""
from pathlib import Path
import hashlib,importlib.util,json,struct
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('fan_core_regression',HERE/'test_render.py');core=importlib.util.module_from_spec(spec);spec.loader.exec_module(core)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
reference=HERE.parent/'background_widget_contract/references/GSState.cpp';gs=reference.read_text();assert 'const GSVector4i v2 = (prim == GS_TRIANGLEFAN) ? vtx_buff.xyhead'in gs
pins=dict(core.pins);pins.update({str(p):sha(p)for p in(Path(__file__),HERE/'test_render.py',reference,HERE/'derive.py',HERE/'derivation.json')})
def packet(groups):
 chunks=[]
 for pairs in groups:chunks.append(struct.pack('<2Q',0x1000000000008000|len(pairs),14)+b''.join(struct.pack('<2Q',value,reg)for value,reg in pairs))
 payload=b''.join(chunks);qwc=len(payload)//16;return struct.pack('<4I',0x10000000|qwc,0,0,0x50000000|qwc)+payload+struct.pack('<4I',0x60000000,0,0,0)
def coordinates(points):return [((0x6c00+x*16)|((0x7200+y*16)<<16),5)for x,y in points]
background=(17,29,45,201);source=(84,132,196,64);rgba=int.from_bytes(bytes(source),'little');expected=bytes([background[k]+(source[k]-background[k])*64//128 for k in range(3)]+[64])*64
points=[(4,4),(8,0),(8,8),(0,8),(0,0),(8,0)];checked=cases=0
for primitive in(0x145,0x14d,0x545,0x54d):
 for duplicate,split in((False,False),(True,False),(False,True)):
  vertices=coordinates(([(4,4)]*4+points[1:])if duplicate else points);prefix=[(0xd,0x47),(0x8000000044,0x42),(0,0x49),(primitive,0),(rgba,1)]
  groups=[prefix+vertices[:3],vertices[3:]]if split else[prefix+vertices];status,out,actual,initial=core.run(packet(groups),8,8,background=background)
  assert status==0 and actual==expected,(hex(primitive),duplicate,split,out,actual[:32].hex(),expected[:32].hex())
  assert out[5]==(7 if duplicate else 4)and out[6]==(3 if duplicate else 0)and out[7]==64,out;cases+=1;checked+=len(actual)
# An incomplete fan must not leak its first anchor across a new PRIM.
groups=[[(0x14d,0),(rgba,1),*coordinates([(0,0),(8,0)]),(0x14d,0),*coordinates(points)]]
status,out,actual,initial=core.run(packet(groups),8,8,background=background);assert status==0 and actual==expected and out[5:8]==[4,0,64],out;cases+=1;checked+=len(actual)
# A late unsupported register leaves all pixels and previous counters unchanged.
p=packet([[(0x14d,0),(rgba,1),*coordinates(points),(0,0x77)]]);status,out,actual,initial=core.run(p,8,8,background=background);assert status!=0 and actual==initial and out[2:9]==[0]*7;negatives=1
assert all(sha(p)==h for p,h in pins.items())
report=dict(status='passed',fan_cases=cases,fan_compared_pixel_bytes=checked,fan_negative_cases=negatives,prior_core_raster_cases=core.cases,prior_negative_cases=core.negatives,source_pins=pins,scope=__doc__)
(HERE/'fan_verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps({k:v for k,v in report.items()if k!='source_pins'}))
