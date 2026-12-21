"""Identify the original companion factory/class without claiming its native execution."""
from pathlib import Path
import csv,hashlib,importlib.util,json,struct,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
spec=importlib.util.spec_from_file_location('companion_elf',BASE/'initial_input_contract/source_pin.py');elf=importlib.util.module_from_spec(spec);spec.loader.exec_module(elf);raw=elf.original()
folder=BASE/'background_widget_contract/export_01';entries={int(r['address'],16)for r in csv.DictReader((folder/'functions.tsv').read_text().splitlines(),delimiter='\t')};active=False;words={}
for row in csv.DictReader((folder/'instructions.tsv').read_text().splitlines(),delimiter='\t'):
 pc=int(row['address'],16)
 if pc in entries:active=pc==0x15d9e4
 if active:
  b=bytes.fromhex(row['bytes']);assert b==elf.raw(raw,pc,4);words[pc]=int.from_bytes(b,'little')
assert len(words)==13
klass=0x1c59f0;parent=struct.unpack('<I',elf.raw(raw,klass,4))[0];size=struct.unpack('<I',elf.raw(raw,klass+0x44,4))[0];name=elf.raw(raw,klass+4,32).split(b'\0')[0].decode('ascii')
assert(parent,size,name)==(0x1c4208,0xec0,'stSimpleBmp')
# Execute the wrapper using its original verified words to observe the actual
# generic factory class argument and original caller argument forwarding.
spec=importlib.util.spec_from_file_location('companion_machine',BASE/'scene_construction_contract/original.py');source=importlib.util.module_from_spec(spec);spec.loader.exec_module(source);machine=source.Parent(include=());machine.words=words;calls=[]
def service(pc):
 assert pc==0x14b32c,hex(pc);args=[machine.r[i]&0xffffffff for i in range(4,9)];assert args==[klass,0x1234,0x4567,0x6780,13],args;calls.append(dict(entry=pc,arguments=args));machine.r[2]=0x2400000
machine.api=service;result,steps=machine.invoke(0x15d9e4,0x1234,0x4567,0x6780,13);assert result==0x2400000 and len(calls)==1
paths=[Path(__file__),elf.ELF,folder/'functions.tsv',folder/'instructions.tsv',BASE/'initial_screen/source/00108dd8.analysis.c']
report=dict(status='passed',factory=0x15d9e4,class_id=klass,class_name=name,parent=parent,object_bytes=size,original_instructions=steps,calls=calls,source_pins={str(p):hashlib.sha256(p.read_bytes()).hexdigest()for p in paths},scope='Original wrapper/class identity only. Shared bitmap construction, hooks, packets, resource owners and integration remain unfinished.')
(HERE/'bitmap_dependency.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8');print(json.dumps({k:v for k,v in report.items()if k!='source_pins'}))
