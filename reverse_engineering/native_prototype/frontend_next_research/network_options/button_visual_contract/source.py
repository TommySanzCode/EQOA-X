"""Read-only original NTGUI words and exact export provenance."""
from pathlib import Path
import csv,hashlib,json,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;RESEARCH=HERE.parent
sys.path.insert(0,str(RESEARCH/'focus_navigation_contract'))
from source_pin import original,offset
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def listing():
 data=original();words={};pins={};functions={}
 for folder in sorted(HERE.glob('export_*')):
  if not folder.is_dir():continue
  for name in ('instructions.tsv','functions.tsv','decompiled.c'):pins[str((folder/name).relative_to(HERE))]=sha(folder/name)
  for row in csv.DictReader((folder/'functions.tsv').read_text().splitlines(),delimiter='\t'):functions[row['address']]=row['name']
  for row in csv.DictReader((folder/'instructions.tsv').read_text().splitlines(),delimiter='\t'):
   address=int(row['address'],16);raw=bytes.fromhex(row['bytes']);at=offset(data,address,4)
   assert len(raw)==4 and data[at:at+4]==raw
   word=int.from_bytes(raw,'little');assert address not in words or words[address]==word;words[address]=word
 helper=RESEARCH/'initial_composition_contract/export_02/instructions.tsv'
 pins['../initial_composition_contract/export_02/instructions.tsv']=sha(helper)
 for row in csv.DictReader(helper.read_text().splitlines(),delimiter='\t'):
  address=int(row['address'],16)
  if 0x19fe68<=address<0x19fefc:
   raw=bytes.fromhex(row['bytes']);at=offset(data,address,4);assert data[at:at+4]==raw
   words[address]=int.from_bytes(raw,'little')
 return data,words,pins,functions
if __name__=='__main__':
 data,words,pins,functions=listing()
 report=dict(original_elf_sha256=hashlib.sha256(data).hexdigest(),original_words=len(words),functions=functions,source_pins=pins,
  scope='Every exported instruction checked against the original ELF; body-byte metadata does not define assumed contiguous ranges.')
 (HERE/'source_evidence.json').write_text(json.dumps(report,indent=2)+'\n')
 (HERE/'source_words.json').write_text(json.dumps({f'{a:08x}':f'{w:08x}'for a,w in words.items()},indent=2)+'\n')
 print(json.dumps({'words':len(words),'functions':len(functions)}))
