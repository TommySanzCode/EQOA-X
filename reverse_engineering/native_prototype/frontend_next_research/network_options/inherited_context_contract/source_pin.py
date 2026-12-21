"""Original NTGUI parent-context words; no mutation of earlier contracts."""
from pathlib import Path
import csv,hashlib,importlib.util,json,struct
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
spec=importlib.util.spec_from_file_location('inherited_elf',BASE/'initial_input_contract/source_pin.py')
elf=importlib.util.module_from_spec(spec);spec.loader.exec_module(elf)
ENTRIES=(0x14b164,0x14b798,0x14c778,0x14c900,0x14cba8,0x14cc54,0x14cdd8,0x14d070,0x14d5bc,0x14d678,
 0x14d7c4,0x14d7d4,0x14e194,0x14e218,0x14e294,0x14e2a8,0x14e2d0,
 0x14ebb0,0x14ebbc,0x14fc5c,0x14fcfc,0x14fd98,0x14ff34,0x150054,
 0x15065c,0x1506bc,0x1507ec,0x150900,0x150930,0x150a2c,0x150a60,
 0x150ae4,0x150ba0,0x152678,0x1629fc,0x162a50,0x162ac8)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def groups(folder):
 entries={int(r['address'],16)for r in csv.DictReader((folder/'functions.tsv').read_text().splitlines(),delimiter='\t')}
 result={};current=None
 for r in csv.DictReader((folder/'instructions.tsv').read_text().splitlines(),delimiter='\t'):
  a=int(r['address'],16)
  if a in entries:current=a;result[current]=[]
  if current is not None:result[current].append(r)
 return result
def build():
 data=elf.original();all_rows={};pins={}
 for folder in sorted(HERE.glob('export_[0-9][0-9]')):
  all_rows.update(groups(folder))
  for name in ('functions.tsv','instructions.tsv','decompiled.c'):pins[str(folder/name)]=sha(folder/name)
 source=HERE/'source';source.mkdir(exist_ok=True);records=[]
 for a in ENTRIES:
  rows=all_rows[a];end=max(int(r['address'],16)+4 for r in rows);raw=elf.raw(data,a,end-a)
  for r in rows:assert elf.raw(data,int(r['address'],16),4)==bytes.fromhex(r['bytes'])
  p=source/f'{a:08x}.bin';p.write_bytes(raw)
  t=source/f'{a:08x}.tsv';t.write_text('address\tbytes\tassembly\n'+''.join('\t'.join(r[k]for k in('address','bytes','assembly'))+'\n'for r in rows))
  records.append(dict(address=a,bytes=len(raw),binary=str(p),sha256=sha(p),listing=str(t),listing_sha256=sha(t)))
 literals=[]
 for a,n,label in((0x1c28b0,0x11c,'stCore static metadata'),(0x1c2bb0,0x138,'stComposite metadata'),(0x1c6400,0x11c,'stYasButton metadata'),(0x1c4208,0x11c,'stPrimitive metadata')):
  raw=elf.raw(data,a,n);literals.append(dict(address=a,bytes=n,label=label,hex=raw.hex(),sha256=hashlib.sha256(raw).hexdigest()))
 pins.update({str(elf.ELF):sha(elf.ELF),str(BASE/'initial_input_contract/original_integer.py'):sha(BASE/'initial_input_contract/original_integer.py')})
 report=dict(schema=1,elf_sha256=elf.ELF_SHA,ranges=records,literals=literals,inputs=pins,
  scope='Exact original integer words with explicit class/packet services; authored valid acyclic widget trees, not a full widget implementation.')
 (HERE/'source_evidence.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(dict(routines=len(records),bytes=sum(r['bytes']for r in records))))
def program(addresses=None):
 report=json.loads((HERE/'source_evidence.json').read_text());data=elf.original();words={}
 for row in report['ranges']:
  if addresses is not None and row['address']not in addresses:continue
  raw=Path(row['binary']).read_bytes();assert sha(row['binary'])==row['sha256'] and raw==elf.raw(data,row['address'],len(raw))
  words.update(zip(range(row['address'],row['address']+len(raw),4),struct.unpack('<'+'I'*(len(raw)//4),raw)))
 return data,words
if __name__=='__main__':build()
