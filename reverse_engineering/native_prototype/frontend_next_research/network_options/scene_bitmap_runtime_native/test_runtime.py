from pathlib import Path
import ctypes,hashlib,importlib.util,json,os,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent;HOST=HERE/'host';HOST.mkdir(exist_ok=True)
names=['bitmap_factory_native/factory.cpp','bitmap_factory_native/root_properties.cpp','bitmap_factory_native/bitmap_properties.cpp','bitmap_packets_native/packets.cpp','root_class_native/root.cpp','widget_properties_native/properties.cpp','widget_hooks_native/hooks.cpp','widget_packets_native/packets.cpp','extended_widget_packets_native/packets.cpp','inherited_context_contract/native/context.cpp','core_resources_native/resources.cpp','label_lifecycle_native/label.cpp','label_lifecycle_native/font_measure.cpp','label_backend_contract/native/backend.cpp','callback_lists_native/callbacks.cpp','text_draw_native/draw.cpp','text_layout_native/text.cpp','font_native/font.cpp','live_geometry_native/geometry.cpp','hierarchy_links_native/links.cpp','property_transaction_native/transaction.cpp','widget_property_lifecycle_native/properties.cpp','composite_property_native/properties.cpp','scene_construction_native/scene.cpp']
units=[HERE/n for n in ('runtime.cpp','children.cpp','list_order.cpp','property_owner.cpp','event_owner.cpp','scene_owner.cpp','common_owner.cpp','common_construction.cpp','fixture.cpp','complete_fixture.cpp')]+[BASE/n for n in names]+[BASE/'button_property_native/properties.cpp',BASE/'common_controls_native/controls.cpp']
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def short(p):
 b=ctypes.create_unicode_buffer(32768);n=ctypes.windll.kernel32.GetShortPathNameW(str(p),b,len(b));assert 0<n<len(b),p;return b.value
spec=importlib.util.spec_from_file_location('property_scene_elf',BASE/'initial_input_contract/source_pin.py');elf=importlib.util.module_from_spec(spec);spec.loader.exec_module(elf);raw=elf.original()
(HOST/'ellipsis.bin').write_bytes(elf.raw(raw,0x503480,4));(HOST/'scene_resources.bin').write_bytes(elf.raw(raw,0x4c6aa0,0x4fd000-0x4c6aa0))
(HOST/'common_icons.rgba').write_bytes(elf.raw(raw,0x1b8e10,3200))
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
tests=sys.argv[1:]or['regression','root','scene'];outputs=[];pins={str(p):sha(p)for p in [*units,Path(__file__),HERE/'runtime.hpp',HERE/'scene_owner.hpp',HERE/'children.hpp',elf.ELF]}
for test in tests:
 source=HERE/f'test_{test}.cpp';pins[str(source)]=sha(source)
 command=['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-fno-fast-math','-ffp-contract=off','-Wall','-Wextra','-Werror','-Wno-misleading-indentation',*map(short,units),short(source),'-o',str(HOST/f'{test}.exe')]
 r=subprocess.run(command,capture_output=True,text=True,env=env,timeout=120);(HOST/f'{test}_compile.log').write_text(r.stdout+r.stderr,encoding='utf-8')
 if r.returncode:print(r.stdout+r.stderr)
 r.check_returncode()
 for fontname in ('JAPANESE.PF','EUROPEAN.PF'):
  font=BASE/'font_recovery/assets'/fontname;pins[str(font)]=sha(font)
  args=[str(HOST/f'{test}.exe'),str(font),str(HOST/'ellipsis.bin')]
  if test=='scene':args +=[str(HOST/'scene_resources.bin'),str(HOST/f'scene_{font.stem}.trace.bin')]
  if test=='operations':args +=[str(HOST/'scene_resources.bin'),str(HOST/f'operations_{font.stem}')]
  if test=='fixture':args +=[str(HOST/'scene_resources.bin'),str(HOST/f'fixture_{font.stem}.bin')]
  if test in('bitmap','complete'):args +=[str(HOST/'scene_resources.bin'),str(HOST/'common_icons.rgba'),str(HOST/(f'{test}_{font.stem}'+('.trace.bin'if test=='bitmap'else'.bin')))]
  r=subprocess.run(args,capture_output=True,text=True,env=env,timeout=30);(HOST/f'{test}_{font.stem}.log').write_text(r.stdout+r.stderr,encoding='utf-8')
  print(test,fontname,r.stdout[-2500:]+r.stderr)
  r.check_returncode();outputs.append(dict(test=test,font=fontname,output=r.stdout.strip()))
assert all(sha(Path(p))==h for p,h in pins.items())
report=dict(status='passed',outputs=outputs,source_pins=pins,scope='Real retained root/factory/property transaction integration; named unsupported original services remain boundaries. No complete rendering or PS2-runtime claim.')
(HERE/('_'.join(tests)+'_verification.json')).write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
