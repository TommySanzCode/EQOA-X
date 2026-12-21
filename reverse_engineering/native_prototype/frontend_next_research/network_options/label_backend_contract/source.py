"""Original label backend registration and query instructions."""
from pathlib import Path
import csv,hashlib,json,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'focus_navigation_contract'))
from source_pin import original,offset
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def listing():
 data=original();words={};pins={}
 for folder in HERE.glob('export_*'):
  if not folder.is_dir():continue
  for name in('instructions.tsv','functions.tsv','decompiled.c'):pins[str((folder/name).relative_to(HERE))]=sha(folder/name)
  for row in csv.DictReader((folder/'instructions.tsv').read_text().splitlines(),delimiter='\t'):
   a=int(row['address'],16);raw=bytes.fromhex(row['bytes']);at=offset(data,a,4);assert data[at:at+4]==raw;words[a]=int.from_bytes(raw,'little')
 return data,words,pins
if __name__=='__main__':
 data,words,pins=listing();report=dict(original_elf_sha256=hashlib.sha256(data).hexdigest(),words=len(words),source_pins=pins)
 (HERE/'source_words.json').write_text(json.dumps({f'{a:08x}':f'{w:08x}'for a,w in sorted(words.items())},indent=2)+'\n');(HERE/'source_evidence.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
