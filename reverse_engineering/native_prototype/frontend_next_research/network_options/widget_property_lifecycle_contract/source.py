"""Pin existing exact exported words; no new whole-program analysis."""
from pathlib import Path
import csv,hashlib,importlib.util,json,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
spec=importlib.util.spec_from_file_location('property_elf',BASE/'focus_navigation_contract/source_pin.py');elf=importlib.util.module_from_spec(spec);spec.loader.exec_module(elf)
FUNCTIONS={**{a:BASE/'inherited_context_contract/export_02'for a in(0x14e7f8,0x14b738,0x14b778,0x14cba8,0x14cc54,0x14ce80)},0x15662c:BASE/'button_visual_contract/export_01',0x19fe68:BASE/'initial_composition_contract/export_02'}
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def listing():
 data=elf.original();words={};rows=[];pins={}
 for entry,folder in FUNCTIONS.items():
  entries={int(r['address'],16)for r in csv.DictReader((folder/'functions.tsv').read_text().splitlines(),delimiter='\t')};active=False;selected=[]
  for r in csv.DictReader((folder/'instructions.tsv').read_text().splitlines(),delimiter='\t'):
   a=int(r['address'],16)
   if a in entries:active=a==entry
   if not active:continue
   raw=bytes.fromhex(r['bytes']);assert len(raw)==4 and raw==elf.raw(data,a,4);words[a]=int.from_bytes(raw,'little');selected.append(a)
  assert selected,hex(entry)
  rows.append(dict(entry=entry,words=len(selected),first=min(selected),last=max(selected),unexported=[a for a in range(min(selected),max(selected)+4,4)if a not in selected]))
  for n in('functions.tsv','instructions.tsv','decompiled.c'):pins[str(folder/n)]=sha(folder/n)
 pins[str(elf.ELF)]=sha(elf.ELF);pins[str(BASE/'focus_navigation_contract/source_pin.py')]=sha(BASE/'focus_navigation_contract/source_pin.py')
 assert int.from_bytes(elf.raw(data,0x1c2978,4),'little')==0x14e7f8
 return data,words,pins,rows
def main():
 data,w,p,r=listing();report=dict(original_sha256=hashlib.sha256(data).hexdigest(),functions=r,source_pins=p,core_parent_c8=dict(address=0x1c2978,word=0x14e7f8),scope='Only verified exported original words; comparisons include full16-byte memcmp and instruction delay slots.')
 (HERE/'source_evidence.json').write_text(json.dumps(report,indent=2)+'\n');(HERE/'source_words.json').write_text(json.dumps({f'{a:08x}':f'{v:08x}'for a,v in w.items()},indent=2)+'\n');print(json.dumps(dict(words=len(w),functions=len(r))))
if __name__=='__main__':main()
