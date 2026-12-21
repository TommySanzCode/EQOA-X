"""Whole original cold-cache draw versus separate cache model/native geometry."""
import hashlib,json,os,random,struct,subprocess,unittest
from pathlib import Path
from original import Machine,HERE,base,BUFFER,bits,flt,signed
from cache_model import Cache,Font,next_utf8

OUT=HERE/'host';FONT_DIR=HERE.parent/'font_recovery'
LABELS=[b'Network Settings',b'Add Setting',b'Edit Setting',b'Delete Setting',b'Test Connection ']
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def normalize(state):
 cache=state['cache'];origin=min(x['address']for x in cache)
 result=[]
 for row in cache:
  w=row['words'];result.append(dict(record=(row['address']-origin)//32,code=w[0],uploaded=w[1],slot=signed(w[2]),
   face=w[4]-base.FONT if w[4]else 0,bitmap=w[5]-base.FONT if w[5]else 0,metrics=w[6]-base.FONT if w[6]else 0))
 return result
def geometry_command(font,g,state):
 layout=state['layout'];record=state['cache'][0]['words']
 values=list(g.metrics)+[g.width,g.height,layout[1],layout[2],layout[4],layout[6],layout[7],record[2]]
 values+=list(struct.unpack_from('<2I',font,g.face+0x14))
 values+=state['glyph']+state['projection']+state['position']+state['color']
 return ' '.join(map(str,values+[signed(state['advance_override']),state['extra_advance']]))
class StreamTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  OUT.mkdir(exist_ok=True);cls.instructions=cls.cases=cls.values=cls.payload_bytes=0;cls.commands=[];cls.expected=[];cls.metadata=[];cls.raw_traces=[]
  cls.inputs={str(p):sha(p)for p in [HERE/'original.py',HERE/'source.py',HERE/'source_words.json',HERE/'source_evidence.json',HERE/'cache_model.py',Path(__file__)]}
  for name in('JAPANESE.PF','EUROPEAN.PF'):cls.inputs[str(FONT_DIR/'assets'/name)]=sha(FONT_DIR/'assets'/name)
  compiler=Path('C:/msys64/mingw64/bin/g++.exe');cls.env=dict(os.environ);cls.env['PATH']=str(compiler.parent)+os.pathsep+cls.env.get('PATH','')
  source=HERE.parent/'font_geometry/geometry_bridge.cpp'
  run=subprocess.run([str(compiler),'-std=c++17','-O2','-Wall','-Wextra','-Werror','-ffp-contract=off','-fno-fast-math',str(source),'-o',str(OUT/'geometry.exe')],env=cls.env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
  (OUT/'compile.log').write_text(run.stdout);run.check_returncode()
  for p in(source,source.with_name('geometry.hpp')):cls.inputs[str(p)]=sha(p)
  for p in(HERE/'references').glob('*'):cls.inputs[str(p)]=sha(p)
 def machine(self,name,scale=0x3f2e147a,spacing=0,position=(0.,0.)):
  raw=(FONT_DIR/'assets'/name).read_bytes();m=Machine(raw);type(self).instructions+=m.initialize()
  # Empty actual wrapper prepares the original transforms/ordinary flags.
  x=m.draw(b'\0',scale=scale,spacing=spacing,position=position);type(self).instructions+=x['instructions']
  self.assertEqual(x['result'],1);self.assertFalse(m.calls)
  return raw,m,Cache(raw)
 def check(self,raw,m,model,text,cap=4096,resume=False,wrapper=False,**kwargs):
  x=m.draw(text,capacity=cap,**kwargs)if wrapper else m.stream(text,capacity=cap,resume=resume,**kwargs)
  expected=model.stream(text,cap,resume,prefix=4 if wrapper else 0);s=x['state'];cls=type(self)
  self.assertEqual(x['result'],1 if wrapper and expected!=-1 else expected)
  self.assertEqual(s['cursor']-base.TEXT,model.cursor)
  self.assertEqual(normalize(s),model.normalized());self.assertEqual(s['layout'],model.layout)
  self.assertEqual(s['face']-base.FONT if s['face']else 0,model.face);self.assertEqual(s['material_pending'],model.material)
  self.assertEqual(len(bytes.fromhex(x['packet_hex'])),model.used*16)
  self.assertFalse(m.calls);self.assertEqual(s['draw_enabled'],1);self.assertEqual(s['renderer_2c0'],0)
  actions=[];geometry=None;font=Font(raw)
  for e in x['events']:
   if e['event']=='geometry':geometry=e['state'];continue
   if e['event']!='return':continue
   if e['kind']=='glyph' and e['result']==0:
    self.assertIsNotNone(geometry);g=font.lookup(e['args'][1]);self.assertIsNotNone(g)
    packet=bytes.fromhex(e['packet_hex'])[-640:]
    self.assertEqual(struct.unpack_from('<QQ',packet,48),(0x302ec0000000800c,0x512))
    expected_geometry=[1,struct.unpack_from('<Q',packet,32)[0],0x302ec0000000800c,0x512]+e['after']['position']+list(struct.unpack_from('<144I',packet,64))
    cls.commands.append(geometry_command(raw,g,geometry));cls.expected.append(expected_geometry);cls.metadata.append((text.hex(),e['args'][1],cap))
    actions.append(('geometry',e['args'][1],normalize(geometry)[0]['record'],40));geometry=None
   if e['kind']=='upload' and e['result']==1:
    record=e['after']['cache'][0]['words'];g=font.lookup(record[0]);self.assertIsNotNone(g)
    cw,ch=e['after']['layout'][1:3];pixels=bytearray(cw*ch);source=font.pixels4(g)
    for y in range(g.height):pixels[(y+1)*cw+1:(y+1)*cw+1+g.width]=source[y*g.width:(y+1)*g.width]
    payload=bytes(pixels[i]|pixels[i+1]<<4 for i in range(0,len(pixels),2));qwords=(len(payload)+15)//16
    packet=bytes.fromhex(e['packet_hex']);tag=struct.pack('<QQ',0x0800000000000000+qwords,0);offset=packet.find(tag)
    self.assertGreaterEqual(offset,0);self.assertEqual(packet[offset+16:offset+16+len(payload)],payload)
    cells=128//cw;position=(record[2]%cells*cw)<<32|(record[2]//cells*ch)<<48
    self.assertIn(struct.pack('<QQ',position,0x51),packet)
    cls.payload_bytes+=len(payload);actions.append(('upload',record[0],normalize(e['after'])[0]['record'],qwords+9))
   if e['kind']=='format' and e['result']==1:
    record=e['after']['cache'][0]['words'];g=font.lookup(record[0]);palette=bytes(v for c in font.palette4(g.face)for v in c)
    packet=bytes.fromhex(e['packet_hex']);self.assertEqual(len(packet),128)
    tag,address=struct.unpack_from('<II',packet,112)
    self.assertEqual(tag,0x30000004) # DMA REF: four qwords remain font-owned.
    self.assertEqual(address,base.FONT+g.face+font.u32(g.face+0x54))
    self.assertEqual(m.bytes(address,64),palette);cls.payload_bytes+=64
    actions.append(('palette',record[0],normalize(e['after'])[0]['record'],8))
   if e['kind']=='material' and e['result']==1:
    self.assertEqual(len(bytes.fromhex(e['packet_hex'])),64);record=e['after']['cache'][0]['words']
    actions.append(('material',record[0],normalize(e['after'])[0]['record'],4))
  self.assertEqual(actions,model.actions)
  cls.cases+=1;cls.instructions+=x['instructions'];cls.values+=32+len(actions)*4
  return x
 def test_actual_labels_and_fractional_pen(self):
  for name in('JAPANESE.PF','EUROPEAN.PF'):
   for scale,spacing,pos in[(0x3f1930bd,0,(0.,0.)),(0x3f2e147a,-3,(-12.375,9.125)),(0x3f1eb851,7,(140.75,-3.5))]:
    raw,m,c=self.machine(name,scale,spacing,pos)
    for text in LABELS:self.check(raw,m,c,text+b'\0',wrapper=True,scale=scale,spacing=spacing,position=pos)
 def test_recency_eviction_faces_and_missing_fallback(self):
  for name in('JAPANESE.PF','EUROPEAN.PF'):
   raw,m,c=self.machine(name)
   for text in [b'ABBA',b'ABCDABACD',b'AAAABBBBCCCCDDDD',b' A A ',b'A\xf0\x9f\x98\x80B',b'\xed\xa0\x98A\xe3\x81\x82B',b'\xef\xbb\xbfA\xef\xbf\xbeB\xef\xbf\xbfC']:
    self.check(raw,m,c,text+b'\0')
 def test_capacities_and_real_resume(self):
  for name in('JAPANESE.PF','EUROPEAN.PF'):
   for cap in [0,1,7,8,9,44,45,46,48,49,50,88,89,90,125,126,127,165,166,167,205,206,245,246]:
    raw,m,c=self.machine(name);text=b'ABBA\0';x=self.check(raw,m,c,text,cap)
    first=x
    for nextcap in [0,8,44,45,48,49,89,128,4096]:
     if x['result']==0:break
     x=self.check(raw,m,c,text,nextcap,resume=True)
    self.assertEqual(x['result'],0)
    if name=='JAPANESE.PF' and cap in(8,45,49,89):type(self).raw_traces.append(dict(capacity=cap,first=first,last=x))
 def test_truncated_structural_utf8(self):
  malformed=[b'\x80',b'\xbf',b'\xc2',b'\xe3\x81',b'\xf0\x90\x80',b'\xf8\x80\x80\x80',b'\xc2A',b'\xe0\x80A',b'\xf0\x80\x80A']
  accepted=[b'\xc0\x80',b'\xc1\x81',b'\xe0\x81\x81',b'\xf0\x80\x81\x81',b'\xf7\xbf\xbf\xbf']
  for name in('JAPANESE.PF','EUROPEAN.PF'):
   for prefix in(b'',b'AB'):
    for tail in malformed+accepted:
     raw,m,c=self.machine(name);x=self.check(raw,m,c,prefix+tail+b'\0')
     self.assertEqual(x['result'],0)
 def test_packet_initialized_padding_is_not_geometry(self):
  name='JAPANESE.PF';raw,m,c=self.machine(name);a=self.check(raw,m,c,b'ABBA\0',fill=0)
  raw,m,c=self.machine(name);b=self.check(raw,m,c,b'ABBA\0',fill=0xa5)
  pa,pb=bytes.fromhex(a['packet_hex']),bytes.fromhex(b['packet_hex']);self.assertEqual(len(pa),len(pb))
  changed=[i for i,(x,y)in enumerate(zip(pa,pb))if x!=y]
  # Source leaves some DMA/VIF padding untouched. Every defined texture and
  # 12-vertex geometry field above must still compare exactly in both runs.
  (OUT/'padding.json').write_text(json.dumps(dict(changed_offsets=changed,bytes=len(pa),scope='Preinitialized zero versus0xa5 padding; source-defined payload and geometry separately checked.'),indent=2)+'\n')
 def test_plzcw_retains_high_lanes(self):
  raw=(FONT_DIR/'assets/JAPANESE.PF').read_bytes();m=Machine(raw);w=(0x1c<<26)|(4<<21)|(5<<11)|4
  for low,high in[(0,0xffffffff),(1,0xfffffffe),(0x7fffffff,0x80000000),(0x80000001,0x40000000)]:
   m.r[4]=low|(high<<32)|(0x12345678<<64);m.r[5]=0xfedcba98765432100123456789abcdef;m.plain(w)
   expected=[]
   for value in(low,high):
    sign=value>>31;n=0
    for bit in range(30,-1,-1):
     if(value>>bit&1)!=sign:break
     n+=1
    expected.append(n)
   self.assertEqual(m.r[5],(0xfedcba9876543210<<64)|expected[0]|expected[1]<<32)
 @classmethod
 def tearDownClass(cls):
  if not cls.commands:return
  run=subprocess.run([str(OUT/'geometry.exe')],input=str(len(cls.commands))+'\n'+'\n'.join(cls.commands)+'\n',env=cls.env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=60);run.check_returncode()
  actual=run.stdout.splitlines();assert len(actual)==len(cls.expected)
  words=0;reserved_differences=[]
  for i,(line,expected)in enumerate(zip(actual,cls.expected)):
   got=list(map(int,line.split()));reserved={11+12*v for v in range(12)}
   self_defined=[k for k in range(len(expected))if k not in reserved];words+=len(self_defined)
   if len(got)!=len(expected)or any(got[k]!=expected[k]for k in self_defined):
    (OUT/'geometry_mismatch.json').write_text(json.dumps(dict(index=i,case=cls.metadata[i],expected=expected,actual=got),indent=2));raise AssertionError(('Full-stream native geometry mismatch',i,cls.metadata[i]))
   for k in reserved:
    assert got[k]==0
    if got[k]!=expected[k]:reserved_differences.append(dict(case=i,word=k,original=expected[k],native=got[k]))
  assert all(sha(p)==h for p,h in cls.inputs.items())
  (OUT/'partial_traces.json').write_text(json.dumps(cls.raw_traces,indent=2)+'\n')
  (OUT/'reserved_stq_lane.json').write_text(json.dumps(dict(reference='references/GSRegs.h:1024 STQ fourth word is _PAD1; references/GSState.cpp:1397 consumes S/T/Q only',differences=reserved_differences),indent=2)+'\n')
  report=dict(status='awaiting_unittest_result',stream_calls=cls.cases,geometry_cases=len(cls.commands),geometry_consumed_words=words,reserved_stq_lane_differences=len(reserved_differences),cache_and_action_values=cls.values,texture_payload_bytes=cls.payload_bytes,original_instructions=cls.instructions,external_services=0,inputs=cls.inputs,
   limits='Actual original whole ordinary draw and three-record cache through emitted packets under bounded host binary32 arithmetic; source cache model and compiled native geometry independently compared. No EE/VU flags/timing/exception guarantees, actual PS2 execution, GS rasterization, Xbox glyph-stream execution or whole-screen parity.')
  (OUT/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items()if k!='inputs'}))
if __name__=='__main__':
 import sys
 result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(StreamTests))
 p=OUT/'verification.json'
 if p.exists():
  report=json.loads(p.read_text());report['status']='passed'if result.wasSuccessful()else'failed';report['tests']=result.testsRun;p.write_text(json.dumps(report,indent=2)+'\n')
 sys.exit(0 if result.wasSuccessful()else 1)
