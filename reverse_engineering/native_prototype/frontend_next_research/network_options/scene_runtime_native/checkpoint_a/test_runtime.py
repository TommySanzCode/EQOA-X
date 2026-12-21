from pathlib import Path
import hashlib,json,os,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent;HOST=HERE/'host';HOST.mkdir(exist_ok=True)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
names=['factory_lifecycle_native/factory.cpp','factory_lifecycle_native/children.cpp','widget_properties_native/properties.cpp','widget_hooks_native/hooks.cpp','widget_packets_native/packets.cpp','extended_widget_packets_native/packets.cpp','inherited_context_contract/native/context.cpp','core_resources_native/resources.cpp']
files=[HERE/'runtime.cpp',HERE/'test_runtime.cpp']+[BASE/n for n in names]
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
command=['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror','-Wno-misleading-indentation','-static-libgcc','-static-libstdc++',*map(str,files),'-o',str(HOST/'runtime.exe')]
r=subprocess.run(command,capture_output=True,text=True,env=env);(HOST/'compile.log').write_text(r.stdout+r.stderr);r.check_returncode()
r=subprocess.run([str(HOST/'runtime.exe')],capture_output=True,text=True,env=env);(HOST/'test.log').write_text(r.stdout+r.stderr);r.check_returncode()
report=dict(status='passed',output=r.stdout.strip(),scope='Retained real Factory/Children/hooks/Core resource/shared packet index with Composite scalar context. Two unparented Shells complete; Button retains actual private Pane and allocated Label then reports unsupported Label prehook154428. This is a tested construction prefix, not a complete Network Settings scene.',emulator_executed=False,inputs={str(p):sha(p)for p in files+[HERE/'runtime.hpp',Path(__file__),BASE/'core_resources_native/original_table.inc']})
(HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items()if k!='inputs'},indent=2))
