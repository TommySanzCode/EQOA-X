from pathlib import Path
import hashlib,importlib.util,json,os,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent;HOST=HERE/'host';HOST.mkdir(exist_ok=True)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
names=['root_class_native/factory.cpp','root_class_native/root_properties.cpp','root_class_native/root.cpp','widget_properties_native/properties.cpp','widget_hooks_native/hooks.cpp','widget_packets_native/packets.cpp','extended_widget_packets_native/packets.cpp','inherited_context_contract/native/context.cpp','core_resources_native/resources.cpp','label_lifecycle_native/label.cpp','label_lifecycle_native/font_measure.cpp','label_backend_contract/native/backend.cpp','callback_lists_native/callbacks.cpp','text_draw_native/draw.cpp','text_layout_native/text.cpp','font_native/font.cpp','live_geometry_native/geometry.cpp','hierarchy_links_native/links.cpp']
files=[HERE/'runtime.cpp',HERE/'children.cpp',HERE/'list_order.cpp']+[BASE/n for n in names]
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
spec=importlib.util.spec_from_file_location('scene_root_source_elf',BASE/'initial_input_contract/source_pin.py');elf=importlib.util.module_from_spec(spec);spec.loader.exec_module(elf)
raw=elf.original();literal=elf.raw(raw,0x503480,4);assert literal==b'...\0';(HOST/'ellipsis.bin').write_bytes(literal)
fonts=[BASE/'font_recovery/assets'/n for n in('JAPANESE.PF','EUROPEAN.PF')];outputs=[]
tests=['regression','root'] if len(sys.argv)==1 else sys.argv[1:]
for test in tests:
 command=['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-fno-fast-math','-ffp-contract=off','-Wall','-Wextra','-Werror','-Wno-misleading-indentation','-static-libgcc','-static-libstdc++',*map(str,files),str(HERE/f'test_{test}.cpp'),'-o',str(HOST/f'{test}.exe')]
 r=subprocess.run(command,capture_output=True,text=True,env=env);(HOST/f'{test}_compile.log').write_text(r.stdout+r.stderr);r.check_returncode()
 for font in fonts:
  r=subprocess.run([str(HOST/f'{test}.exe'),str(font),str(HOST/'ellipsis.bin')],capture_output=True,text=True,env=env);(HOST/f'{test}_{font.stem}.log').write_text(r.stdout+r.stderr)
  if r.returncode:print(r.stdout+r.stderr);r.check_returncode()
  outputs.append(dict(test=test,font=font.name,output=r.stdout.strip()))
report=dict(status='passed',outputs=outputs,scope='Root-capable retained scene owner integration; only named executed services are claimed.',emulator_executed=False,inputs={str(p):sha(p)for p in files+fonts+[elf.ELF,HERE/'runtime.hpp',HERE/'children.hpp',Path(__file__),*[HERE/f'test_{n}.cpp'for n in tests],HOST/'ellipsis.bin',HERE/'derivation.json']})
(HERE/('verification.json'if tests==['regression','root']else '_'.join(tests)+'_verification.json')).write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items()if k!='inputs'},indent=2))
