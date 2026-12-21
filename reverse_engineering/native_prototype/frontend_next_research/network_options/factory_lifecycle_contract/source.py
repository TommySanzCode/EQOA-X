"""Verify original lifecycle instructions and class catalogue, read-only."""
from pathlib import Path
import csv,hashlib,importlib.util,json,struct,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
spec=importlib.util.spec_from_file_location('lifecycle_original_elf',BASE/'initial_input_contract/source_pin.py');elf=importlib.util.module_from_spec(spec);spec.loader.exec_module(elf)
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def listing():
 raw=elf.original();words={};pins={}
 for parent in (BASE/'widget_factory_contract',HERE):
  for folder in sorted(parent.glob('export_[0-9][0-9]')):
   if not folder.is_dir():continue
   for name in ('instructions.tsv','functions.tsv','decompiled.c'):pins[str(folder/name)]=sha(folder/name)
   for row in csv.DictReader((folder/'instructions.tsv').read_text().splitlines(),delimiter='\t'):
    address=int(row['address'],16);blob=bytes.fromhex(row['bytes'])
    if len(blob)!=4 or blob!=elf.raw(raw,address,4):raise ValueError('Original instruction differs')
    value=int.from_bytes(blob,'little')
    if address in words and words[address]!=value:raise ValueError('Conflicting original instruction')
    words[address]=value
 return words,pins
def main():
 raw=elf.original();words,pins=listing();classes=[]
 definitions=json.loads((BASE/'widget_factory_contract/metadata.json').read_text())['classes']
 for record in definitions:
  address=record['id'];blob=elf.raw(raw,address,0x140)
  values=struct.unpack('<80I',blob)
  classes.append(dict(id=address,parent=values[0],name=record['name'],object_bytes=values[0x44//4],raw_hex=blob.hex(),sha256=hashlib.sha256(blob).hexdigest(),global_init=values[0x48//4],inherit_init=values[0x4c//4],pre_hook=values[0x54//4],post_hook=values[0x58//4],middle_hook=values[0x5c//4],destructor_hook=values[0x60//4]))
 pins[str(elf.ELF)]=sha(elf.ELF);pins[str(BASE/'widget_properties_native/handoff.json')]=sha(BASE/'widget_properties_native/handoff.json');pins[str(BASE/'widget_factory_contract/metadata.json')]=sha(BASE/'widget_factory_contract/metadata.json');pins[str(BASE/'initial_input_contract/source_pin.py')]=sha(BASE/'initial_input_contract/source_pin.py')
 report=dict(elf_sha256=sha(elf.ELF),words=len(words),classes=classes,inputs=pins,scope='Original generic lifecycle/class metadata and concrete hook source; callback/native implementation boundaries are declared by each test.')
 (HERE/'source_evidence.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(dict(classes=len(classes),words=len(words))))
if __name__=='__main__':main()
