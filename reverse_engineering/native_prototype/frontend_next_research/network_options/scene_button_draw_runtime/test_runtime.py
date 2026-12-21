"""Fresh retained scene link with canonical Button drawing and real parent/child owners."""
from pathlib import Path
import ctypes,hashlib,json,os,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent;PRIOR=BASE/'scene_bitmap_runtime_native';HOST=HERE/'host';HOST.mkdir(exist_ok=True)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
prior=json.loads((BASE/'scene_primitive_updates_aligned_runtime/verification.json').read_text());pins=dict(prior['source_pins'])
units=[]
for p in map(Path,prior['production_sources']):
 if p==BASE/'scene_primitive_updates_runtime/owner.cpp':p=HERE/'owner.cpp'
 if p==BASE/'scene_primitive_updates_aligned_runtime/fixture.cpp':p=HERE/'fixture.cpp'
 units.append(p)
units.append(BASE/'button_draw_native/draw.cpp');assert len(units)==57
for p in(Path(__file__),*units,HERE/'owner.hpp',HERE/'fixture.hpp',HERE/'derive.py',HERE/'derivation.json',HERE/'test_fixture.cpp',BASE/'button_draw_native/draw.hpp'):pins[str(p)]=sha(p)
for name in('scene_primitive_updates_aligned_runtime',):
 seal=BASE/name/'handoff.json';r=json.loads(seal.read_text());pins[str(seal)]=sha(seal)
 for row in r.get('files',[]):assert sha(row['path'])==row['sha256'],row['path']
 for p,h in r.get('inputs',r.get('source_pins',{})).items():assert sha(p)==h,p
def short(p):
 b=ctypes.create_unicode_buffer(32768);n=ctypes.windll.kernel32.GetShortPathNameW(str(p),b,len(b));assert 0<n<len(b);return b.value
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
r=subprocess.run(['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-fno-fast-math','-ffp-contract=off','-Wall','-Wextra','-Werror','-Wno-misleading-indentation',*map(short,units),short(HERE/'test_fixture.cpp'),'-o',str(HOST/'fixture.exe')],env=env,capture_output=True,text=True,timeout=120)
(HOST/'compile.log').write_text(r.stdout+r.stderr,encoding='utf-8',newline='\n')
if r.returncode:print(r.stdout+r.stderr)
r.check_returncode();outputs=[]
for name in('JAPANESE','EUROPEAN'):
 font=BASE/'font_recovery/assets'/f'{name}.PF';args=[str(HOST/'fixture.exe'),str(font),str(PRIOR/'host/ellipsis.bin'),str(PRIOR/'host/scene_resources.bin'),str(PRIOR/'host/common_icons.rgba'),str(HOST/f'button_{name}.bin')]
 for p in args[1:5]:pins[p]=sha(p)
 r=subprocess.run(args,env=env,capture_output=True,text=True,timeout=30);print(name,r.stdout+r.stderr);r.check_returncode();outputs.append(dict(font=name,path=args[-1],bytes=Path(args[-1]).stat().st_size,sha256=sha(args[-1])))
assert all(sha(p)==h for p,h in pins.items())
(HERE/'verification.json').write_text(json.dumps(dict(status='passed',production_units=len(units),production_sources=list(map(str,units)),outputs=outputs,source_pins=pins,scope=__doc__+' First inactive Button invokes actual initialized Core alternate14d678 and enters real pane14c778; stops before missing Pane166bac dirty update. Active properties retain a real Runtime boundary, not simulated success. Core/context prefix uses declared scalar raster, no PS2 pixel/runtime or hardware qualification.'),indent=2)+'\n',encoding='utf-8',newline='\n')
