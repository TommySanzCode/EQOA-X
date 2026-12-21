from pathlib import Path
import hashlib,importlib.util,json,os,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent;HOST=HERE/'host'
def load(name,p):
 s=importlib.util.spec_from_file_location(name,p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
elf=load('scene_prefix_elf',BASE/'initial_input_contract/source_pin.py');original=elf.original();payload=elf.raw(original,0x4c6aa0,0x4fd000-0x4c6aa0);(HOST/'scene_resources.bin').write_bytes(payload)
report=json.loads((HERE/'verification.json').read_text());files=[Path(p)for p in report['inputs']if p.endswith('.cpp')and not Path(p).name.startswith('test_')]
for p in(HERE/'list_order.cpp',HERE/'scene_owner.cpp',HERE/'test_scene.cpp',BASE/'scene_construction_native/scene.cpp'):
 if p not in files:files.append(p)
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
cmd=['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-fno-fast-math','-ffp-contract=off','-Wall','-Wextra','-Werror','-Wno-misleading-indentation','-static-libgcc','-static-libstdc++',*map(str,files),'-o',str(HOST/'scene.exe')]
r=subprocess.run(cmd,env=env,capture_output=True,text=True);(HOST/'scene_compile.log').write_text(r.stdout+r.stderr)
if r.returncode:print(r.stdout+r.stderr);r.check_returncode()
outputs=[];fonts=[BASE/'font_recovery/assets'/n for n in('JAPANESE.PF','EUROPEAN.PF')]
for font in fonts:
 r=subprocess.run([str(HOST/'scene.exe'),str(font),str(HOST/'ellipsis.bin'),str(HOST/'scene_resources.bin'),str(HOST/f'scene_{font.stem}.trace.bin')],env=env,capture_output=True,text=True);(HOST/f'scene_{font.stem}.log').write_text(r.stdout+r.stderr)
 if r.returncode:print(r.stdout+r.stderr);r.check_returncode()
 outputs.append(dict(font=font.name,summary=r.stdout.splitlines()[0],assertions=r.stdout.splitlines()[-1]))
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();paths=files+fonts+[Path(__file__),HERE/'runtime.hpp',HERE/'scene_owner.hpp',elf.ELF,HOST/'scene_resources.bin']
report=dict(status='passed',outputs=outputs,scope='Actual original scene-constructor prefix through first unimplemented post-creation property request. Native Factory/Root/private children/resources/PF/list/hide are executed; no later scene node or service is invented.',inputs={str(p):sha(p)for p in paths})
(HERE/'scene_verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items()if k!='inputs'},indent=2))
