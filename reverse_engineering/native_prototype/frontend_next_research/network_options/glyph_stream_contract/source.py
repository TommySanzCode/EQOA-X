"""Snapshot existing disassembly after checking every word against owned ELF."""
from pathlib import Path
import csv,hashlib,json,struct
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[3]
ELF=ROOT/'extracted/NTGUI2.ELF'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def offset(data,address,count):
 phoff=struct.unpack_from('<I',data,28)[0];size,n=struct.unpack_from('<HH',data,42)
 for i in range(n):
  kind,off,va,_,filesz,_,_,_=struct.unpack_from('<8I',data,phoff+i*size)
  if kind==1 and va<=address and address+count<=va+filesz:return off+address-va
 raise ValueError(('Unmapped original address',hex(address),count))
def create():
 raw=ELF.read_bytes();assert sha(ELF)=='c47d4740c52bdf6204d7c7ffdac7c54f2b68a0374d0932688cffabc6c01ac223'
 words={};assembly={};pins={};functions={}
 for name in('font_recovery','font_render_contract','text_layout_contract','text_draw_contract'):
  for directory in sorted((HERE.parent/name).glob('export_*')):
   if not directory.is_dir():continue
   for file in('functions.tsv','instructions.tsv','decompiled.c'):
    p=directory/file;pins[str(p.resolve())]=sha(p)
   for row in csv.DictReader((directory/'functions.tsv').read_text().splitlines(),delimiter='\t'):functions[row['address']]=row
   for row in csv.DictReader((directory/'instructions.tsv').read_text().splitlines(),delimiter='\t'):
    a=int(row['address'],16);b=bytes.fromhex(row['bytes']);assert len(b)==4
    at=offset(raw,a,4);assert raw[at:at+4]==b,hex(a)
    w=int.from_bytes(b,'little');assert a not in words or words[a]==w
    words[a]=w;assembly[a]=row['assembly'].lstrip('_')
 payload=[dict(address=a,word=words[a],assembly=assembly[a])for a in sorted(words)]
 (HERE/'source_words.json').write_text(json.dumps(payload,indent=2)+'\n')
 result=dict(original_elf=str(ELF),original_elf_sha256=sha(ELF),source_words_sha256=sha(HERE/'source_words.json'),words=len(words),functions=functions,inputs=pins,
  scope='Existing individually byte-verified export snapshot. The interpreter executes only reached instructions; routine counts are not behavioral coverage.')
 (HERE/'source_evidence.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(dict(words=len(words),functions=len(functions))))
def listing():
 evidence=json.loads((HERE/'source_evidence.json').read_text());assert sha(ELF)==evidence['original_elf_sha256']
 assert sha(HERE/'source_words.json')==evidence['source_words_sha256']
 rows=json.loads((HERE/'source_words.json').read_text());return {r['address']:r['word']for r in rows},{r['word']:r['assembly']for r in rows}
if __name__=='__main__':create()
