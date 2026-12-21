"""Native upload/transaction/lifetime tests and independent PSMCT32/filter model."""
from pathlib import Path
import ctypes,hashlib,json,os,re,struct,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent;HOST=HERE/'host';HOST.mkdir(exist_ok=True)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def short(p):
 b=ctypes.create_unicode_buffer(32768);n=ctypes.windll.kernel32.GetShortPathNameW(str(p),b,len(b));assert 0<n<len(b);return b.value
units=[HERE/'render.cpp',BASE/'pane_raster_native/pane.cpp',BASE/'background_raster_v2/raster.cpp',HERE/'test_render.cpp']
inputs=[*units,HERE/'render.hpp',Path(__file__),BASE/'pane_raster_native/pane.hpp',BASE/'background_raster_v2/raster.hpp',BASE/'live_geometry_native/geometry.hpp',*sorted((HERE/'reference').glob('*'))]
pins={str(p):sha(p)for p in inputs};env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
r=subprocess.run(['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-fno-fast-math','-ffp-contract=off','-Wall','-Wextra','-Werror','-Wno-misleading-indentation',*map(short,units),'-o',str(HOST/'test.exe')],env=env,capture_output=True,text=True,timeout=120)
(HOST/'compile.log').write_text(r.stdout+r.stderr,encoding='utf-8',newline='\n');r.check_returncode()
r=subprocess.run([str(HOST/'test.exe'),str(HOST/'addresses.bin'),str(HOST/'samples.bin')],env=env,capture_output=True,text=True,timeout=90);print(r.stdout+r.stderr);r.check_returncode()
tables=(HERE/'reference/GSTables.cpp').read_text()
def table(name,rows,columns):
 text=tables.split(name,1)[1].split('=',1)[1].split(';',1)[0];values=list(map(int,re.findall(r'\b\d+\b',text)));assert len(values)==rows*columns;return[values[i*columns:(i+1)*columns]for i in range(rows)]
blocks=table('_blockTable32',4,8);columns=table('columnTable32',8,8)
addresses=struct.unpack('<786432I',(HOST/'addresses.bin').read_bytes());n=0
for base in(0,1,31,32,0x3000,16383):
 for pitch in(1,2,7,63):
  for y in range(128):
   for x in range(256):
    expected=(base*256+((y//32)*pitch+x//64)*8192+blocks[y%32//8][x%64//8]*256+columns[y%8][x%8]*4)%4194304//4
    assert addresses[n]==expected,(base,pitch,x,y,addresses[n],expected);n+=1
def texel(x,y):return(16+x*20,24+y*20,x*7+y*5,128)
def sample(u,v,mode):
 x,fx=divmod(u-8,16);y,fy=divmod(v-8,16)
 def pos(p):return min(7,max(0,p))if mode else p%8
 a,b,c,d=(texel(pos(xx),pos(yy))for xx,yy in((x,y),(x+1,y),(x,y+1),(x+1,y+1)))
 return tuple((a[k]+(b[k]-a[k])*fx//16)+((c[k]+(d[k]-c[k])*fx//16)-(a[k]+(b[k]-a[k])*fx//16))*fy//16 for k in range(4))
def sat(n):return min(255,max(0,n))
data=(HOST/'samples.bin').read_bytes();stride=32+1024;assert len(data)==768*stride
writes=0
for off in range(0,len(data),stride):
 du,dv,flip,mode,alpha,pixels,taps,covered=struct.unpack_from('<8I',data,off);expected=bytearray([37])*1024;count=0
 for y in range(8):
  for x in range(8):
   u=du+16*(8-x if flip&1 else x);v=dv+16*(8-y if flip&2 else y);color=sample(u,v,mode);sa=sat(color[3]*alpha//128)
   if sa:
    p=((y+3)*16+x+2)*4;expected[p:p+4]=bytes((*[sat(37+(color[k]-37)*sa//128)for k in range(3)],sa));count+=1
 assert data[off+32:off+stride]==expected,(du,dv,flip,mode,alpha)
 assert covered==64 and pixels==count and 64<=taps<=256
 writes+=count
assert all(sha(p)==h for p,h in pins.items())
report=dict(status='passed',native_assertions=int(r.stdout.split()[0]),address_cases=n,render_cases=len(data)//stride,compared_frame_bytes=768*1024,alpha_passing_writes=writes,source_pins=pins,scope=__doc__+' Independent table-based address and integer shading/filter reference; coverage is an authored integral quad. No PS2 runtime equivalence claim.')
(HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n');print({k:v for k,v in report.items()if k!='source_pins'})
