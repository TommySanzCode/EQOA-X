"""Real partial effects, missing/malformed resources and explicit unsupported leaves."""
from pathlib import Path
import ctypes,hashlib,json,os,subprocess
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def short(p):
 b=ctypes.create_unicode_buffer(32768);n=ctypes.windll.kernel32.GetShortPathNameW(str(p),b,len(b));assert 0<n<len(b);return b.value
units=[HERE/'mesh.cpp',HERE/'boundaries.cpp',BASE/'core_resources_native/resources.cpp'];pins={str(p):sha(p)for p in(Path(__file__),*units,HERE/'mesh.hpp',HERE/'sample_math.hpp',BASE/'core_resources_native/resources.hpp',BASE/'core_resources_native/original_table.inc')};env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
r=subprocess.run(['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror','-Wno-misleading-indentation',*map(short,units),'-o',str(HERE/'boundaries.exe')],env=env,capture_output=True,text=True)
if r.returncode:print(r.stdout+r.stderr)
r.check_returncode();r=subprocess.run([str(HERE/'boundaries.exe')],env=env,capture_output=True,text=True);print(r.stdout+r.stderr);r.check_returncode();report=json.loads(r.stdout);assert all(sha(p)==h for p,h in pins.items());report.update(source_pins=pins,scope=__doc__)
(HERE/'boundaries_verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n')
