"""Original retained normal frame through real Bitmap inherited/color/geometry/UV update and actual draw/upload headers; no successful service substitutions.

PF backend descriptor addresses are explicit fixture bindings from the frozen
ordinary-PFont oracle. Only the four comparable shared cache fields are added
to the native/source world record; full PFont rendering/cursor ownership is not
claimed. Initial cache comes only from the retained constructor's BEFORE image.
"""
from pathlib import Path
import hashlib,importlib.util,inspect,json,re,struct,sys,textwrap
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent;REF=BASE/'text_layout_contract'
def load(n,p):s=importlib.util.spec_from_file_location(n,p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
text=load('label_scene_text_original',REF/'original.py');elf=load('label_scene_elf',BASE/'initial_input_contract/source_pin.py');raw=elf.original();assert text.SOURCE[0]==raw
class Words(dict):
 def __missing__(self,pc):
  if pc&3:raise KeyError(pc)
  value=int.from_bytes(elf.raw(raw,pc,4),'little');self[pc]=value;return value
 def __contains__(self,pc):
  if dict.__contains__(self,pc):return True
  if pc&3:return False
  try:b=elf.raw(raw,pc,4)
  except ValueError:return False
  self[pc]=int.from_bytes(b,'little');return True
class Stop(set):
 def __init__(self):super().__init__({0x10dab0,0x10db28,0x136e68,0x1387f0});self.hits=[]
 def __contains__(self,pc):
  found=super().__contains__(pc)
  if found:self.hits.append(pc)
  return found
class Machine(text.Machine):
 def __init__(self,font):super().__init__(font);self.words=Words()
focus=text.composition.base
run_source=textwrap.dedent(inspect.getsource(focus.Machine.run));assert run_source.count('self.steps>=100000')==1 and run_source.count('while pc!=0xfffffffc:')==1
run_source=run_source.replace('self.steps>=100000','self.steps>=4000000').replace('while pc!=0xfffffffc:','while pc!=0xfffffffc:\n        if pc in self.stops:return');namespace=dict(focus.__dict__);exec(run_source,namespace);Machine.run=namespace['run']
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
table=b''.join(struct.pack('<I',int(v,16))for v in re.findall(r'0x([0-9a-fA-F]{8})',(BASE/'core_resources_native/original_table.inc').read_text()));assert len(table)==65540
classes=(0x1c28b0,0x1c4208,0x1c6400,0x1c37d8,0x1c7478,0x1c2d08,0x1c2bb0,0x1c2a20,0x1c59f0)
cache_addresses=(0x50288c,text.STATE+0x58,0x502890,text.STATE+0x3c)
refs=(Path(__file__),elf.ELF,BASE/'initial_input_contract/source_pin.py',BASE/'initial_input_contract/original_integer.py',BASE/'focus_navigation_contract/original.py',BASE/'focus_navigation_contract/navigation_model.py',BASE/'focus_navigation_contract/source_pin.py',BASE/'initial_composition_contract/original_runner.py',BASE/'initial_composition_contract/source_tools.py',BASE/'font_geometry/original.py',REF/'original.py',REF/'source.py',BASE/'core_resources_native/original_table.inc',BASE/'font_render_contract/RENDER_CONTRACT.md',BASE/'font_render_contract/source/00100718.instructions.tsv',BASE/'font_render_contract/source/00152818.instructions.tsv',BASE/'font_render_contract/source/00100548.instructions.tsv',BASE/'font_render_contract/source/0017f598.instructions.tsv',BASE/'font_recovery/source/0017f250.analysis.c',BASE/'font_recovery/source/0017f250.bin')
pins={str(p):sha(p)for p in refs}
for relative,h in text.SOURCE[3].items():p=REF/relative;assert sha(p)==h;pins[str(p)]=h
rows=[]
for name in('JAPANESE','EUROPEAN'):
 font_path=BASE/'font_recovery/assets'/f'{name}.PF';font=font_path.read_bytes();pins[str(font_path)]=sha(font_path)
 native_path=HERE/'host'/f'bitmap_{name}.bin';native=native_path.read_bytes();pins[str(native_path)]=sha(native_path);assert struct.unpack_from('<2I',native)==(0x31585442,1)
 # Read only the16 BEFORE-cache bytes, never native final state/measurements.
 initial_cache=native[1053712:1053728];assert len(initial_cache)==16
 seed_path=BASE/'scene_event_runtime_native/host'/f'events_{name}.bin';seed=seed_path.read_bytes();pins[str(seed_path)]=sha(seed_path);h=struct.unpack_from('<16I',seed);assert h[:2]==(0x31564553,1);root=h[2];used=struct.unpack_from('<I',seed,64)[0];world=seed[68:68+3068+used];m=Machine(font);m.stops=Stop();m.setup()
 # Execute actual callback-table construction; bind selected real callbacks.
 # Full152818/100228 application/bootstrap ownership is outside this fixture.
 _,table_steps=m.invoke(0x100718);callback_table=m.bytes(0xb03980,56)
 assert struct.unpack_from('<I',callback_table,0x2c)[0]==0x100548 and struct.unpack_from('<I',callback_table,0x34)[0]==0x1005a0
 m.store(0x10dd704,4,struct.unpack_from('<I',callback_table,0x2c)[0]);m.store(0x10dd70c,4,struct.unpack_from('<I',callback_table,0x34)[0])
 _,initial_color_steps=m.invoke(0x17f598,128,128,128,128)
 assert m.bytes(text.STATE+0x70,16)==struct.pack('<4f',1,1,1,1)==native[1053728:1053744]
 for i,cls in enumerate(classes):m.write(cls,world[i*336:(i+1)*336])
 m.write(0x502ed4,world[3024:3068]);m.write(0x4000000,world[3068:]);m.write(0x10cd6d0,table);m.store(0x502eac,4,1)
 for a,v in zip(cache_addresses,struct.unpack('<4I',initial_cache)):m.store(a,4,v)
 m.store(0x10e4778,4,0x6000000);m.store(0x6000000,4,0x6000010);m.store(0x6000004,4,0x6000010);m.store(0x6000008,4,511);m.zero(0x6000010,8192);m.store(0x6000010,4,0x70000000)
 for a,v in((0x502f00,0),(0x502f10,640),(0x502f14,448),(0x502f18,0),(0x502f1c,0),(0x502f28,0)):m.store(a,4,v)
 error=None
 try:m.invoke(0x14c778,root)
 except(AssertionError,ValueError)as e:error=str(e)
 final=b''.join(m.bytes(cls,336)for cls in classes)+m.bytes(0x502ed4,44)+b''.join(struct.pack('<I',m.load(a,4))for a in(0x502f00,0x502f18,0x502f1c))+m.bytes(0x4000000,used)
 after_cache=b''.join(struct.pack('<I',m.load(a,4))for a in cache_addresses)
 final+=b''.join(struct.pack('<I',m.load(a,4))for a in(0x10e4778,0x6000000,0x6000004,0x6000008))+m.bytes(0x6000010,8192)+m.bytes(0x10cd6d0,65540)+m.bytes(0x502eac,4)+after_cache+m.bytes(text.STATE+0x70,16)
 dest=HERE/f'probe_{name}.bin';dest.write_bytes(final);rows.append(dict(font=name,root=hex(root),final_queue_count=m.load(root+0x19a0,4),original_instructions=m.steps,callback_table_instructions=table_steps,initial_color_instructions=initial_color_steps,stops=list(map(hex,m.stops.hits)),stopped_object=hex(m.r[4]&0xffffffff),return_address=hex(m.r[31]&0xffffffff),error=error,queued_calls=(m.load(0x6000004,4)-0x6000010)//16,unique_fetched_words=len(m.words),initial_cache=list(struct.unpack('<4I',initial_cache)),final_cache=list(struct.unpack('<4I',after_cache)),native_initial_cache_read=dict(path=str(native_path),offset=1053712,bytes=16),final_world_sha256=sha(dest)))
assert all(sha(p)==h for p,h in pins.items());report=dict(status='observed',results=rows,source_pins=pins,scope=__doc__+' Literal ELF instruction fetches, finite original PFont/VU reference operations and explicit backend fixture descriptors. Native/source initial cache equality is an input, not proof of original bootstrap/cold-cache history. Four PFont uniform-color fields are also compared. Actual100718 table and17f598 initialization execute, but full152818/100228 bootstrap and renderer/cursor ownership remain open. No PS2 runtime/pixel claim.')
(HERE/'original_probe.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps({k:v for k,v in report.items()if k!='source_pins'}))
