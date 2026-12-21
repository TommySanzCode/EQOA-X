"""Extend the frozen property metadata with the exact original SimpleBmp table."""
from pathlib import Path
import hashlib,importlib.util,json,struct,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
spec=importlib.util.spec_from_file_location('bitmap_property_elf',BASE/'initial_input_contract/source_pin.py');elf=importlib.util.module_from_spec(spec);spec.loader.exec_module(elf);raw=elf.original()
klass=0x1c59f0;parent=struct.unpack('<I',elf.raw(raw,klass,4))[0];size=struct.unpack('<I',elf.raw(raw,klass+0x44,4))[0];table,count=struct.unpack('<2I',elf.raw(raw,klass+0x64,8));table_bytes=elf.raw(raw,table,count*20)
assert(parent,size,count)==(0x1c4208,0xec0,15)
kinds={0x152550:'Copy4',0x15255c:'Copy4',0x152650:'Copy4',0x152580:'Shift4',0x152590:'Copy4',0x1525d0:'Indirect16'}
properties=[];native=[]
for key,width,setter,offset,default in sorted(struct.iter_unpack('<5I',table_bytes)):
 assert setter in kinds and offset+width<=size
 value=struct.unpack('<I',elf.raw(raw,default,4))[0]if default else 0;indirect=elf.raw(raw,value,16)if kinds[setter]=='Indirect16'and default else bytes(16)
 properties.append(dict(key=key,bytes=width,setter=setter,destination=offset,default_address=default))
 native.append('{%d,Kind::%s,%d,%d,0x%xULL,{%s}},'%(key,kinds[setter],offset,int(bool(default)),value,','.join('0x%02x'%x for x in indirect)))
original=BASE/'widget_properties_native/metadata.inc';text=original.read_text(encoding='utf-8').replace('eqoa::ntgui_properties','eqoa::ntgui_bitmap_properties')
text=text.replace('static const Class classes[]={','static const Entry entries_1c59f0[]={\n'+'\n'.join(native)+'\n};\nstatic const Class classes[]={',1);last=text.rfind('};\n}');assert last>0;text=text[:last]+'{0x1c59f0,0x1c4208,3776,entries_1c59f0,15},\n'+text[last:]
data=dict(address=klass,parent=parent,name='stSimpleBmp',object_bytes=size,property_table=table,table_hex=table_bytes.hex(),properties=properties)
report=dict(status='generated',class_metadata=data,source_pins={str(p):hashlib.sha256(p.read_bytes()).hexdigest()for p in(Path(__file__),original,elf.ELF)},scope='Bitmap class property metadata only. Existing seven classes remain unchanged; hooks, notification and rendering are separate.')
if '--verify'in sys.argv:
 assert(HERE/'metadata.inc').read_text(encoding='utf-8')==text
 assert json.loads((HERE/'metadata.json').read_text())==report
else:
 (HERE/'metadata.inc').write_text(text,encoding='utf-8');(HERE/'metadata.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
print(json.dumps(dict(status='verified'if'--verify'in sys.argv else'generated',class_id=klass,properties=count,bytes=size)))
