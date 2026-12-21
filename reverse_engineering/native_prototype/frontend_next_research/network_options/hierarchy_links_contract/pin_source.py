from pathlib import Path
import csv,hashlib,importlib.util,json,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('links_pin_oracle',HERE/'original.py');original=importlib.util.module_from_spec(spec);spec.loader.exec_module(original)
def main():
 data,words,inputs=original.program();functions={}
 for p in sorted(HERE.glob('export_*/functions.tsv')):
  for r in csv.DictReader(p.read_text().splitlines(),delimiter='\t'):functions[int(r['address'],16)]=dict(address=int(r['address'],16),body_bytes=int(r['body_bytes']))
 wanted=(0x14b1a8,0x14c3b8,0x14fa50,0x150bf0,0x150c98,0x150cbc,0x150d08,0x152678,0x15268c,0x1526f0,0x152720)
 out=HERE/'source';out.mkdir(exist_ok=True);records=[]
 for a in wanted:
  n=functions[a]['body_bytes'];pos=original.pin.offset(data,a,n);raw=data[pos:pos+n]
  assert all(a+j in words for j in range(0,n,4))
  p=out/f'{a:08x}.bin';p.write_bytes(raw);records.append(dict(address=a,bytes=n,sha256=hashlib.sha256(raw).hexdigest()))
 record=dict(schema=1,elf=str(original.pin.ELF),elf_sha256=hashlib.sha256(data).hexdigest(),functions=records,verified_exported_words=len(words),inputs=inputs,services=[dict(address=0x11b6f0,name='allocate32'),dict(address=0x11b728,name='release32')],scope='Exact word equality and source snapshots.14c3b8/150bf0/150c98 are contextual evidence, not claimed as wholly implemented by this list owner.')
 (HERE/'source_evidence.json').write_text(json.dumps(record,indent=2)+'\n');print(json.dumps(dict(functions=len(records),bytes=sum(r['bytes']for r in records),verified_words=len(words))))
if __name__=='__main__':main()
