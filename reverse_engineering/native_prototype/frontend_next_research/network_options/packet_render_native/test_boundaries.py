from pathlib import Path
import ctypes,hashlib,json,os,subprocess
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
seed=BASE/'scene_draw_runtime_native/probe_JAPANESE.bin';fixture=HERE/'boundary_packet.bin';fixture.write_bytes(seed.read_bytes()[3080+0xd0:3080+0x2d0])
units=[HERE/'render.cpp',HERE/'boundaries.cpp',BASE/'pane_raster_native/pane.cpp'];pins={str(p):sha(p)for p in(Path(__file__),seed,fixture,*units,HERE/'render.hpp',BASE/'pane_raster_native/pane.hpp',BASE/'live_geometry_native/geometry.hpp')}
def short(p):
 b=ctypes.create_unicode_buffer(32768);n=ctypes.windll.kernel32.GetShortPathNameW(str(p),b,len(b));assert 0<n<len(b);return b.value
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
r=subprocess.run(['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror','-Wno-misleading-indentation',*map(short,units),'-o',str(HERE/'boundaries.exe')],env=env,capture_output=True,text=True);(HERE/'boundaries_compile.log').write_text(r.stdout+r.stderr,encoding='utf-8',newline='\n');r.check_returncode()
r=subprocess.run([str(HERE/'boundaries.exe'),str(fixture)],env=env,capture_output=True,text=True);print(r.stdout+r.stderr);r.check_returncode();assert r.stdout=='14 render boundary assertions passed\n';assert all(sha(p)==h for p,h in pins.items())
(HERE/'boundaries_verification.json').write_text(json.dumps(dict(status='passed',assertions=14,source_pins=pins,scope='Empty and actual queues, ownership/alias rejection, short target, late malformed register, unmapped packet, sticky failure and traversal bounds. Pixels/state withheld on failed preflight.'),indent=2)+'\n',encoding='utf-8',newline='\n')
