"""Direct borrowed-buffer API regressions; no original or emulator execution."""
from pathlib import Path
import ctypes as C,hashlib,json,os,struct,subprocess,unittest
HERE=Path(__file__).resolve().parent;HOST=HERE/'boundary_host'
class State(C.Structure):
 _fields_=[('cached_scale',C.c_float),('effective_scale',C.c_float),('cached_spacing',C.c_int32),('pixel_spacing',C.c_int32),('x',C.c_int32),('y',C.c_int32)]
class Request(C.Structure):
 _fields_=[('scale',C.c_float),('x',C.c_int32),('y',C.c_int32),('spacing',C.c_int32),('begin',C.c_uint32),('count',C.c_uint32)]
class Plan(C.Structure):
 _fields_=[('data',C.c_void_p),('bytes',C.c_uint32),('scale',C.c_float),('pixel_spacing',C.c_int32),('x',C.c_int32),('y',C.c_int32)]
class Measure(C.Structure):
 _fields_=[('width',C.c_int32),('height',C.c_int32)]
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
ROWS=[];PINS={};COMMAND=[]

class Tests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  global PINS,COMMAND
  HOST.mkdir(exist_ok=True);compiler=Path('C:/msys64/mingw64/bin/g++.exe')
  sources=[HERE/'draw.cpp',HERE/'direct_boundary_bridge.cpp',HERE.parent/'text_layout_native/text.cpp',HERE.parent/'font_native/font.cpp']
  PINS={str(p):sha(p)for p in [*sources,HERE/'draw.hpp',HERE/'test_boundaries.py',HERE.parent/'text_layout_native/text.hpp',HERE.parent/'font_native/font.hpp']}
  COMMAND=[str(compiler),'-std=c++17','-O2','-fno-fast-math','-ffp-contract=off','-Wall','-Wextra','-Werror','-static-libgcc','-static-libstdc++','-shared',*map(str,sources),'-o',str(HOST/'direct_boundaries.dll')]
  env=dict(os.environ);env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
  run=subprocess.run(COMMAND,env=env,text=True,capture_output=True,timeout=120)
  (HOST/'compile.log').write_text(run.stdout+run.stderr);run.check_returncode()
  cls.dll=C.CDLL(str(HOST/'direct_boundaries.dll'));p=C.c_void_p;n=C.c_size_t
  cls.dll.direct_prepare.argtypes=[p,p,n,p,p];cls.dll.direct_prepare.restype=C.c_uint32
  cls.dll.direct_measure.argtypes=[p,p,n,p,n,C.c_uint32,C.c_int32,p];cls.dll.direct_measure.restype=C.c_uint32
  cls.dll.direct_layout.argtypes=[p];cls.dll.direct_layout.restype=None
  layout=(C.c_uint32*13)();cls.dll.direct_layout(layout)
  wanted=[C.sizeof(State),C.alignment(State),C.sizeof(Request),C.alignment(Request),C.sizeof(Plan),C.alignment(Plan),C.sizeof(Measure),*[getattr(Plan,n).offset for n,_ in Plan._fields_]]
  assert list(layout)==wanted,(list(layout),wanted)
  cls.font_path=HERE.parent/'font_recovery/assets/JAPANESE.PF';cls.font=cls.font_path.read_bytes();PINS[str(cls.font_path)]=sha(cls.font_path)

 def fixture(self):
  arena=(C.c_uint8*512)(*([0xa5]*512));base=C.addressof(arena)
  self.assertEqual(base%C.alignment(Plan),0)
  State.from_buffer(arena,64).__init__(0.25,0.75,-17,-2,13,-9)
  Request.from_buffer(arena,128).__init__(0.5,31,47,33,0,0)
  Plan.from_buffer(arena,192).__init__(None,0x12345678,0.125,-99,-101,103)
  Measure.from_buffer(arena,256).__init__(0x1234567,-0x1234567)
  C.memmove(base+320,b'ABC\0',4)
  font=C.create_string_buffer(self.font)
  return arena,base,font

 def rejected(self,name,expected,call,arena,font):
  before=bytes(arena);font_before=font.raw
  status=call()
  self.assertEqual(status,expected,name)
  self.assertEqual(bytes(arena),before,name+' changed caller arena/state/output/input')
  self.assertEqual(font.raw,font_before,name+' changed borrowed font')
  ROWS.append(dict(name=name,status=status,caller_bytes_unchanged=True,font_bytes_unchanged=True,arena_bytes=len(before)))

 def test_prepare_direct_aliases(self):
  # All pointer alignments are valid; these intentionally overlapping borrowed
  # object regions must be rejected before their typed contents are accessed.
  cases=[('state_text_exact',64,128,192,64,24),('state_text_edge',64,128,192,63,2),
   ('plan_text_exact',64,128,192,192,C.sizeof(Plan)),('plan_text_edge',64,128,192,191,2),
   ('state_plan_exact',64,128,64,320,4),('state_plan_partial',64,128,80,320,4),
   ('request_plan_exact',64,128,128,320,4),('request_plan_partial',64,128,144,320,4),
   ('state_request_exact',64,64,192,320,4),('state_request_partial',64,80,192,320,4)]
  for name,s,r,o,t,n in cases:
   with self.subTest(name=name):
    arena,b,font=self.fixture()
    self.rejected(name,2,lambda:self.dll.direct_prepare(b+s,b+t,n,b+r,b+o),arena,font)

 def test_prepare_adjacent_objects_are_accepted(self):
  arena,b,font=self.fixture();out=64+C.sizeof(State)
  self.assertEqual(out%C.alignment(Plan),0)
  before=bytes(arena);font_before=font.raw
  status=self.dll.direct_prepare(b+64,b+320,4,b+128,b+out)
  self.assertEqual(status,0);p=Plan.from_buffer(arena,out);s=State.from_buffer(arena,64)
  self.assertEqual((p.data,p.bytes,p.scale,p.pixel_spacing,p.x,p.y),(b+320,3,0.5,2,1,0))
  self.assertEqual((s.cached_scale,s.effective_scale,s.cached_spacing,s.pixel_spacing,s.x,s.y),(0.5,0.5,33,2,1,0))
  after=bytes(arena)
  self.assertEqual(after[:64],before[:64]);self.assertEqual(after[out+C.sizeof(Plan):],before[out+C.sizeof(Plan):]);self.assertEqual(font.raw,font_before)
  ROWS.append(dict(name='prepare_adjacent_positive_control',status=0,only_state_and_output_changed=True))

 def test_measure_direct_aliases(self):
  cases=[('state_font_exact','font',64,24,256),('state_font_edge','font',63,2,256),
   ('state_text_exact','text',64,24,256),('state_text_edge','text',63,2,256),
   ('state_output_exact','output',0,0,64),('state_output_partial','output',0,0,84),
   ('output_font_exact','font',256,8,256),('output_font_edge','font',255,2,256),
   ('output_text_exact','text',256,8,256),('output_text_edge','text',255,2,256)]
  for name,kind,offset,n,out in cases:
   with self.subTest(name=name):
    arena,b,font=self.fixture();fp=C.addressof(font);fn=len(self.font);tp=b+320;tn=4
    if kind=='font':fp,fn=b+offset,n
    if kind=='text':tp,tn=b+offset,n
    self.rejected('measure_'+name,2,lambda:self.dll.direct_measure(b+64,fp,fn,tp,tn,0x3f000000,33,b+out),arena,font)

 def test_measure_malformed_font_preserves_pending_cache_change(self):
  bad_version=bytearray(self.font);bad_version[0]=1
  bad_faces=bytearray(self.font);bad_faces[0x58:0x5c]=b'\xff'*4
  for name,raw in [('short_font_header',bytes(8)),('invalid_font_header',bytes(bad_version)),('unbounded_face_count',bytes(bad_faces))]:
   with self.subTest(name=name):
    arena,b,_=self.fixture();font=C.create_string_buffer(raw)
    self.rejected(name,5,lambda:self.dll.direct_measure(b+64,C.addressof(font),len(raw),b+320,4,0x3f000000,33,b+256),arena,font)

 def test_measure_malformed_text_preserves_pending_cache_change(self):
  for raw in (b'ABC',b'\xc3\0',b'A\nB\0'):
   with self.subTest(raw=raw):
    arena,b,font=self.fixture();C.memmove(b+320,raw,len(raw))
    self.rejected('unsupported_text_'+raw.hex(),5,lambda:self.dll.direct_measure(b+64,C.addressof(font),len(self.font),b+320,len(raw),0x3f000000,33,b+256),arena,font)

 def test_prepare_no_draw_preserves_pending_cache_change(self):
  for name,pointer,size in [('null_empty',0,0),('empty_owned',320,4)]:
   arena,b,font=self.fixture();arena[320]=0
   self.rejected(name,1,lambda:self.dll.direct_prepare(b+64,b+pointer if pointer else None,size,b+128,b+192),arena,font)

def main():
 result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
 unchanged=all(sha(p)==h for p,h in PINS.items())
 report=dict(status='passed'if result.wasSuccessful()and unchanged else'failed',tests=result.testsRun,cases=len(ROWS),rows=ROWS,
  source_pins=PINS,source_unchanged=unchanged,command=COMMAND,dll_sha256=sha(HOST/'direct_boundaries.dll'),emulator_executed=False,
  original_instructions_executed=False,scope='Authored direct API boundary tests. Actual Plan references reach prepare(), rather than a bridge-local temporary. Complete512-byte caller arena and borrowed font checked after rejection; positive adjacent-object control verifies aliases are not over-rejected.')
 (HOST/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:report[k]for k in('status','tests','cases','source_unchanged')}))
 if report['status']!='passed':raise SystemExit(1)
if __name__=='__main__':main()
