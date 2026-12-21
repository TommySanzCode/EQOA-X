from pathlib import Path
import ctypes,hashlib,json,os,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent;PRIOR=BASE/'scene_bitmap_runtime_native';HOST=HERE/'host'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
report=json.loads((HERE/'verification.json').read_text());pins=dict(report['source_pins']);units=[Path(p)for p in pins if p.endswith('.cpp')and not Path(p).name.startswith('test_')];assert len(units)==42
for p in(Path(__file__),HERE/'test_owner.cpp'):pins[str(p)]=sha(p)
def short(p):
 b=ctypes.create_unicode_buffer(32768);n=ctypes.windll.kernel32.GetShortPathNameW(str(p),b,len(b));assert 0<n<len(b);return b.value
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','');r=subprocess.run(['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-fno-fast-math','-ffp-contract=off','-Wall','-Wextra','-Werror','-Wno-misleading-indentation',*map(short,units),short(HERE/'test_owner.cpp'),'-o',str(HOST/'owner.exe')],env=env,capture_output=True,text=True,timeout=120);(HOST/'owner_compile.log').write_text(r.stdout+r.stderr,encoding='utf-8',newline='\n')
if r.returncode:print(r.stdout+r.stderr)
r.check_returncode();outputs=[]
for font in('JAPANESE','EUROPEAN'):
 p=BASE/'font_recovery/assets'/f'{font}.PF';ellipsis=PRIOR/'host/ellipsis.bin';pins[str(p)]=sha(p);pins[str(ellipsis)]=sha(ellipsis);r=subprocess.run([str(HOST/'owner.exe'),str(p),str(ellipsis)],env=env,capture_output=True,text=True);print(font,r.stdout+r.stderr);r.check_returncode();outputs.append(dict(font=font,output=r.stdout.strip()))
assert all(sha(p)==h for p,h in pins.items())
(HERE/'owner_verification.json').write_text(json.dumps(dict(status='passed',outputs=outputs,source_pins=pins,scope='Authored retained root/Button/callback/resource-owner checks. Covers real arena state, missing actions, mutable canonical next, true zero allocation, failure prefix, alias rejection, resource reentry and outer-boundary budgets.'),indent=2)+'\n',encoding='utf-8',newline='\n')
