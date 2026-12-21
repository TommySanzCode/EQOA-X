"""Recreate (or verify) callback descriptors directly from the pinned NTGUI ELF."""
from pathlib import Path
import hashlib,importlib.util,json,re,struct,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
spec=importlib.util.spec_from_file_location('event_catalog_elf',BASE/'initial_input_contract/source_pin.py');elf=importlib.util.module_from_spec(spec);spec.loader.exec_module(elf);raw=elf.original()
classes=[int(x,16)for x in re.findall(r'^ \{0x([0-9a-f]+)u,',(BASE/'bitmap_factory_native/metadata.inc').read_text(),re.M)]
assert len(classes)==9
tables=[];lines=['// Generated from pinned original tables; do not hand-edit.','struct EventEntry {Word key,offset;};','struct EventTable {Word address,count;const EventEntry* entries;std::size_t callbacks;};']
for index,cls in enumerate(classes):
 table,count=struct.unpack('<2I',elf.raw(raw,cls+0x64,8));data=elf.raw(raw,table,count*20)
 entries=[struct.unpack_from('<5I',data,i*20)for i in range(count)]
 callbacks=[dict(key=e[0],offset=e[3])for e in sorted(entries)if e[2]==0x15260c]
 tables.append(dict(class_id=cls,address=table,count=count,sha256=hashlib.sha256(data).hexdigest(),callbacks=callbacks))
 if callbacks:lines.append('static constexpr EventEntry event_entries_'+str(index)+'[]={'+','.join('{0x%x,0x%x}'%(e['key'],e['offset'])for e in callbacks)+'};')
lines.append('static constexpr EventTable event_tables[]={')
for index,t in enumerate(tables):lines.append('{0x%x,%d,%s,%d},'%(t['address'],t['count'],'event_entries_'+str(index)if t['callbacks']else'nullptr',len(t['callbacks'])))
lines.append('};');outputs={'event_catalog.inc':'\n'.join(lines)+'\n','event_catalog.json':json.dumps(dict(original_elf_sha256=hashlib.sha256(raw).hexdigest(),original_elf=str(elf.ELF),tables=tables),indent=2)+'\n'}
for name,text in outputs.items():
 if '--write' in sys.argv:(HERE/name).write_text(text,encoding='utf-8')
 else:assert(HERE/name).read_text(encoding='utf-8')==text,name
print(json.dumps(dict(status='generated'if'--write'in sys.argv else'verified',tables=len(tables),callback_descriptors=sum(len(t['callbacks'])for t in tables))))
