from pathlib import Path
import hashlib,importlib.util,json,os,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent;HOST=HERE/'host';HOST.mkdir(exist_ok=True)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
names=['factory_lifecycle_native/factory.cpp','factory_lifecycle_native/children.cpp','widget_properties_native/properties.cpp','widget_hooks_native/hooks.cpp','widget_packets_native/packets.cpp','extended_widget_packets_native/packets.cpp','inherited_context_contract/native/context.cpp','core_resources_native/resources.cpp','label_lifecycle_native/label.cpp','label_lifecycle_native/font_measure.cpp','label_backend_contract/native/backend.cpp','callback_lists_native/callbacks.cpp','text_draw_native/draw.cpp','text_layout_native/text.cpp','font_native/font.cpp','live_geometry_native/geometry.cpp','hierarchy_links_native/links.cpp']
files=[HERE/'runtime.cpp',HERE/'test_runtime.cpp']+[BASE/n for n in names]
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
command=['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-fno-fast-math','-ffp-contract=off','-Wall','-Wextra','-Werror','-Wno-misleading-indentation','-static-libgcc','-static-libstdc++',*map(str,files),'-o',str(HOST/'runtime.exe')]
r=subprocess.run(command,capture_output=True,text=True,env=env);(HOST/'compile.log').write_text(r.stdout+r.stderr);r.check_returncode()
s=importlib.util.spec_from_file_location('runtime_source_elf',BASE/'initial_input_contract/source_pin.py');elf=importlib.util.module_from_spec(s);s.loader.exec_module(elf)
raw=elf.original();literal=elf.raw(raw,0x503480,4);assert literal==b'...\0';(HOST/'ellipsis.bin').write_bytes(literal)
font_files=[BASE/'font_recovery/assets'/n for n in('JAPANESE.PF','EUROPEAN.PF')];outputs=[]
for font in font_files:
 r=subprocess.run([str(HOST/'runtime.exe'),str(font),str(HOST/'ellipsis.bin')],capture_output=True,text=True,env=env);(HOST/(font.stem+'_test.log')).write_text(r.stdout+r.stderr);r.check_returncode();outputs.append(dict(font=font.name,output=r.stdout.strip()))
report=dict(status='passed',outputs=outputs,scope='Retained actual Factory/Children/hooks/Core table/shared index, NTGUI PF Label allocation/measurement, Composite context, canonical child lists, Core/Composite visibility and Pane/Button hit bounds. Unparented and parented Shell/Pane/Button construction completes for both PF collections. Missing resources and unimplemented Primitive layout retain precise stopped prefixes. No root class, complete scene, rendering, or target execution claim.',emulator_executed=False,inputs={str(p):sha(p)for p in files+font_files+[elf.ELF,HERE/'runtime.hpp',Path(__file__),BASE/'core_resources_native/original_table.inc',HOST/'ellipsis.bin']})
(HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items()if k!='inputs'},indent=2))
