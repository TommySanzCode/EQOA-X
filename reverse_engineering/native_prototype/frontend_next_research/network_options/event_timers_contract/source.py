"""Pin timer instructions and data directly against original NTGUI2.ELF."""
from pathlib import Path
import csv,hashlib,json,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'focus_navigation_contract'))
from source_pin import original,offset
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def listing():
 data=original();words={};pins={};functions={}
 for folder in HERE.glob('export_*'):
  if not folder.is_dir():continue
  for name in('instructions.tsv','functions.tsv','decompiled.c'):pins[str((folder/name).relative_to(HERE))]=sha(folder/name)
  for row in csv.DictReader((folder/'functions.tsv').read_text().splitlines(),delimiter='\t'):functions[row['address']]=row['name']
  for row in csv.DictReader((folder/'instructions.tsv').read_text().splitlines(),delimiter='\t'):
   a=int(row['address'],16);raw=bytes.fromhex(row['bytes']);at=offset(data,a,4);assert data[at:at+4]==raw
   w=int.from_bytes(raw,'little');assert a not in words or words[a]==w;words[a]=w
 return data,words,pins,functions
if __name__=='__main__':
 data,words,pins,functions=listing()
 def raw(a,n):at=offset(data,a,n);return data[at:at+n]
 report=dict(original_elf_sha256=hashlib.sha256(data).hexdigest(),words=len(words),functions=functions,source_pins=pins,
  literals={hex(a):raw(a,n).hex()for a,n in((0x4fcda8,80),(0x502ed4,4),(0x502edc,4),(0x502efc,4))})
 (HERE/'source_words.json').write_text(json.dumps({f'{a:08x}':f'{w:08x}'for a,w in sorted(words.items())},indent=2)+'\n')
 (HERE/'source_evidence.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({'words':len(words),'functions':len(functions)}))
