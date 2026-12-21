"""Actual retained Core packet through real queue append and bounded raster model.

Independent closed-form gradient checks validate the declared scalar model,
not PS2 pixel equivalence. Malformed late commands must leave pixels untouched.
"""
from pathlib import Path
import ctypes,hashlib,json,os,struct,subprocess
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
seed=BASE/'scene_draw_runtime_native/probe_JAPANESE.bin';arena=seed.read_bytes()[3080:];packet=arena[0xd0:0x2d0];assert len(packet)==512
units=[HERE/'render.cpp',HERE/'bridge.cpp',BASE/'pane_raster_native/pane.cpp',BASE/'draw_queue_native/queue.cpp']
references=[BASE/'background_widget_contract/references/GSState.cpp',BASE/'glyph_stream_contract/references/GSRegs.h']
gs=references[0].read_text();assert 'ADDR & 0x7F'in gs and 'm_vertex->head = m_vertex->tail = m_vertex->next'in gs
pins={str(p):sha(p)for p in(Path(__file__),seed,*units,HERE/'render.hpp',BASE/'live_geometry_native/geometry.hpp',BASE/'pane_raster_native/pane.hpp',BASE/'draw_queue_native/queue.hpp',*references)}
def short(p):
 b=ctypes.create_unicode_buffer(32768);n=ctypes.windll.kernel32.GetShortPathNameW(str(p),b,len(b));assert 0<n<len(b);return b.value
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
r=subprocess.run(['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror','-Wno-misleading-indentation','-shared',*map(short,units),'-o',str(HERE/'host.dll')],env=env,capture_output=True,text=True);(HERE/'compile.log').write_text(r.stdout+r.stderr,encoding='utf-8',newline='\n')
if r.returncode:print(r.stdout+r.stderr)
r.check_returncode();dll_directory=os.add_dll_directory('C:/msys64/mingw64/bin');lib=ctypes.CDLL(str(HERE/'host.dll'));lib.render_fixture.argtypes=[ctypes.POINTER(ctypes.c_uint8),ctypes.c_uint32,ctypes.POINTER(ctypes.c_uint8),ctypes.c_uint32,ctypes.c_uint32,ctypes.c_uint32,ctypes.c_uint32,ctypes.POINTER(ctypes.c_uint32)];lib.render_fixture.restype=ctypes.c_uint
def run(b,width=640,height=448,stride=None,background=(0,0,0,0)):
 stride=stride or width*4;initial=bytearray([0xcd])*(stride*height)
 for y in range(height):
  for x in range(width):initial[y*stride+x*4:y*stride+x*4+4]=bytes(background)
 pixels=(ctypes.c_uint8*len(initial)).from_buffer_copy(initial);out=(ctypes.c_uint32*18)();result=lib.render_fixture((ctypes.c_uint8*len(b)).from_buffer_copy(b),len(b),pixels,len(pixels),width,height,stride,out)
 return result,list(out),bytes(pixels),bytes(initial)
compared=0;cases=0;negatives=0
for alpha in(0,1,64,110,128,200,255):
 for background in((0,0,0,0),(17,89,201,45)):
  p=bytearray(packet)
  for off in(0x70,0x170,0x190,0x1b0,0x1d0):p[off+3]=alpha
  status,out,actual,initial=run(p,background=background);assert status==0,out
  expected=bytearray(initial)
  if alpha:
   for y in range(448):
    source=(96*448-64*y)//448
    color=bytes([min(255,max(0,background[k]+(source-background[k])*alpha//128))for k in range(3)]+[alpha])
    expected[y*2560:(y+1)*2560]=color*640
  assert actual==expected,dict(alpha=alpha,background=background,first=next((i for i,(a,b)in enumerate(zip(actual,expected))if a!=b),None),actual=list(actual[:12]),expected=list(expected[:12]),out=out)
  assert out[2:7]==[1,2,28,10,8]and out[7]==(286720 if alpha else 0)and out[17]==1,out
  compared+=len(actual);cases+=1
  if alpha==110 and background==(0,0,0,0):(HERE/'root_gradient.rgba').write_bytes(actual)
# Target stride padding and cropping are independent of original640x448 geometry.
status,out,actual,initial=run(packet,63,31,63*4+12);assert status==0 and out[7]==63*31
for y in range(31):assert actual[y*(63*4+12)+63*4:(y+1)*(63*4+12)]==bytes([0xcd])*12
cases+=1
# Flat shading uses the provoking vertex and a PRIM write resets the strip.
p=bytearray(packet);struct.pack_into('<I',p,0x230-0xd0,0x144)
status,out,actual,initial=run(p,37,23);assert status==0 and out[7]==37*23
assert actual==bytes((27,27,27,110))*(37*23);cases+=1;compared+=len(actual)
# Source Composite context before the same Core payload, in one DIRECT block.
context=struct.pack('<4I',0x8002,0x10000000,14,0)+struct.pack('<4I',0x6c10,0x7200,0x98,0)+struct.pack('<4I',2|(5<<16),3|(6<<16),0xc0,0)
p=struct.pack('<4I',0x10000021,0,0,0x50000021)+context+packet[16:496]+packet[496:]
status,out,actual,initial=run(p,9,7);assert status==0 and out[7]==16 and out[9:15]==[0x6c10,0x7200,2,3,5,6],out
expected=bytearray(initial)
for y in range(3,7):
 color=(((96*448-64*y)//448)*110)//128
 for x in range(2,6):expected[(y*9+x)*4:(y*9+x+1)*4]=bytes((color,color,color,110))
assert actual==expected;cases+=1;compared+=len(actual)
for offset,value in((0,0),(12,0),(16,0x800010),(24,15),(0xf0+8-0xd0,0x77),(0x230-0xd0,0x154c),(0x2c0-0xd0,0x70000000),(0x2c0-0xd0+8,1)):
 p=bytearray(packet);struct.pack_into('<I',p,offset,value);status,out,actual,initial=run(p,32,24);assert status!=0 and actual==initial and out[2:9]==[0]*7,(hex(offset),out);negatives+=1
for length in(4,16,64,128,256,500):
 status,out,actual,initial=run(packet[:length],32,24);assert status!=0 and actual==initial;negatives+=1
assert all(sha(p)==h for p,h in pins.items())
report=dict(status='passed',raster_cases=cases,negative_cases=negatives,compared_pixel_bytes=compared,source_pins=pins,production_sources=list(map(str,(HERE/'render.cpp',BASE/'pane_raster_native/pane.cpp',BASE/'draw_queue_native/queue.cpp'))),root_gradient_sha256=sha(HERE/'root_gradient.rgba'),scope=__doc__,references=['https://github.com/PCSX2/pcsx2/blob/master/pcsx2/GS/GSState.cpp','https://github.com/PCSX2/pcsx2/blob/master/pcsx2/GS/GSRegs.h'])
(HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps({k:v for k,v in report.items()if k not in('source_pins','production_sources')}))
