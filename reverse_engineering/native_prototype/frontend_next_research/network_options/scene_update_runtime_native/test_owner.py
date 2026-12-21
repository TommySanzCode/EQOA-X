from pathlib import Path
import ctypes,hashlib,json,os,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;HOST=HERE/'host'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
host=json.loads((HERE/'verification.json').read_text());pins=dict(host['source_pins']);units=[Path(p)for p in pins if p.endswith('.cpp')and not Path(p).name.startswith('test_')]
for p in(Path(__file__),HERE/'test_owner.cpp'):pins[str(p)]=sha(p)
def short(p):
 b=ctypes.create_unicode_buffer(32768);n=ctypes.windll.kernel32.GetShortPathNameW(str(p),b,len(b));assert 0<n<len(b);return b.value
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
r=subprocess.run(['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-fno-fast-math','-ffp-contract=off','-Wall','-Wextra','-Werror','-Wno-misleading-indentation',*map(short,units),short(HERE/'test_owner.cpp'),'-o',str(HOST/'owner.exe')],env=env,capture_output=True,text=True,timeout=120);(HOST/'owner_compile.log').write_text(r.stdout+r.stderr,encoding='utf-8')
if r.returncode:print(r.stdout+r.stderr)
r.check_returncode();r=subprocess.run([str(HOST/'owner.exe')],env=env,capture_output=True,text=True,timeout=30);print(r.stdout+r.stderr);r.check_returncode();assert all(sha(p)==h for p,h in pins.items())
(HERE/'owner_verification.json').write_text(json.dumps(dict(status='passed',output=r.stdout.strip(),source_pins=pins,scope='Actual retained transition dispatch, Core/Composite packet updates, show/hide/FIFO, binding checks and named root drawing boundary.'),indent=2)+'\n',encoding='utf-8')
