from pathlib import Path
import ctypes,hashlib,json,os,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent;PRIOR=BASE/'scene_bitmap_runtime_native';HOST=HERE/'host';HOST.mkdir(exist_ok=True)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
seal=json.loads((PRIOR/'handoff.json').read_text())
for row in seal['files']:assert sha(row['path'])==row['sha256'],row['path']
for p,h in seal['inputs'].items():assert sha(p)==h,p
previous=json.loads((PRIOR/'regression_root_scene_bitmap_boundaries_complete_verification.json').read_text());units=[Path(p)for p in previous['source_pins']if p.endswith('.cpp')and not Path(p).name.startswith('test_')]+[BASE/'widget_frame_native/frame.cpp',HERE/'owner.cpp',HERE/'fixture.cpp',BASE/'core_transition_native/transition.cpp',BASE/'widget_updates_native/update.cpp'];assert len(units)==41
def short(p):
 b=ctypes.create_unicode_buffer(32768);n=ctypes.windll.kernel32.GetShortPathNameW(str(p),b,len(b));assert 0<n<len(b);return b.value
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','');pins=dict(previous['source_pins'])
for p in[Path(__file__),*units,HERE/'owner.hpp',HERE/'fixture.hpp',HERE/'test_fixture.cpp',BASE/'widget_frame_native/frame.hpp',BASE/'core_transition_native/transition.hpp',BASE/'widget_updates_native/update.hpp',PRIOR/'handoff.json']:pins[str(p)]=sha(p)
command=['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-fno-fast-math','-ffp-contract=off','-Wall','-Wextra','-Werror','-Wno-misleading-indentation',*map(short,units),short(HERE/'test_fixture.cpp'),'-o',str(HOST/'fixture.exe')]
r=subprocess.run(command,capture_output=True,text=True,env=env,timeout=120);(HOST/'compile.log').write_text(r.stdout+r.stderr,encoding='utf-8')
if r.returncode:print(r.stdout+r.stderr)
r.check_returncode();outputs=[]
for name in('JAPANESE','EUROPEAN'):
 font=BASE/'font_recovery/assets'/f'{name}.PF';args=[str(HOST/'fixture.exe'),str(font),str(PRIOR/'host/ellipsis.bin'),str(PRIOR/'host/scene_resources.bin'),str(PRIOR/'host/common_icons.rgba'),str(HOST/f'update_{name}.bin')]
 for p in args[1:5]:pins[p]=sha(p)
 r=subprocess.run(args,capture_output=True,text=True,env=env,timeout=30);print(name,r.stdout+r.stderr);r.check_returncode();outputs.append(dict(font=name,output=r.stdout.strip(),path=args[-1],bytes=Path(args[-1]).stat().st_size,sha256=sha(args[-1])))
assert all(sha(p)==h for p,h in pins.items())
report=dict(status='passed',outputs=outputs,source_pins=pins,scope='Actual retained first frame prefix through Core/Composite updates and43 seeded Core transitions. Stops at missing root drawing; normal frame/input/connection remain incomplete.')
(HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
