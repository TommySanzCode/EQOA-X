"""Pinned Label class dispatch and original layout instruction slices."""
from pathlib import Path
import csv,hashlib,json,struct,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'focus_navigation_contract'))
from source_pin import original,offset
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def listing():
 data=original();words={};assembly={};pins={}
 for folder in sorted(HERE.glob('export_*')):
  if not folder.is_dir():continue
  for name in('functions.tsv','instructions.tsv','decompiled.c'):pins[str((folder/name).relative_to(HERE))]=sha(folder/name)
  for row in csv.DictReader((folder/'instructions.tsv').read_text().splitlines(),delimiter='\t'):
   a=int(row['address'],16);raw=bytes.fromhex(row['bytes']);assert len(raw)==4 and data[offset(data,a,4):offset(data,a,4)+4]==raw
   words[a]=int.from_bytes(raw,'little');assembly[words[a]]=row['assembly'].lstrip('_')
 return data,words,assembly,pins
def main():
 data,words,assembly,pins=listing();classes={}
 for name,address in(('stLabel',0x1c37d8),('stPrimitive',0x1c4208),('stCore',0x1c28b0)):
  raw=data[offset(data,address,0x120):offset(data,address,0x120)+0x120]
  classes[name]=dict(address=address,bytes=raw.hex(),methods={hex(i):hex(struct.unpack_from('<I',raw,i)[0])for i in(0x54,0x58,0x5c,0x74,0x78,0x80,0x8c,0xc8)})
 payload=json.dumps({f'{a:08x}':f'{w:08x}'for a,w in sorted(words.items())},indent=2)+'\n';(HERE/'source_words.json').write_text(payload)
 report=dict(original_elf_sha256=hashlib.sha256(data).hexdigest(),words=len(words),source_pins=pins,classes=classes)
 (HERE/'source_evidence.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(dict(words=len(words),classes=classes)))
if __name__=='__main__':main()
