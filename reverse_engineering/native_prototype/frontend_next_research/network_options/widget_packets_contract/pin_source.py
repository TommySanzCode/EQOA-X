from pathlib import Path
import csv,hashlib,importlib.util,json,struct,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('packet_pin_source',HERE/'original.py');source=importlib.util.module_from_spec(spec);spec.loader.exec_module(source)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
 m=source.Oracle();functions={};pins={};out=HERE/'source';out.mkdir(exist_ok=True)
 for folder in sorted(HERE.glob('export_*')):
  if not folder.is_dir():continue
  for name in('instructions.tsv','functions.tsv','decompiled.c'):pins[str(folder/name)]=sha(folder/name)
  for r in csv.DictReader((folder/'functions.tsv').read_text().splitlines(),delimiter='\t'):functions[int(r['address'],16)]=int(r['body_bytes'])
 records=[]
 for a,n in sorted(functions.items()):
  raw=source.get(m.data,a,n);assert all(a+i in m.words for i in range(0,n,4));p=out/f'{a:08x}.bin';p.write_bytes(raw);records.append(dict(address=a,bytes=n,sha256=sha(p)))
 calls=[]
 for context in(0,1):
  for entry in(0x14d998,0x1566dc,0x156478):
   q=source.Oracle(context);raw=bytearray([0x5a]*source.SIZE);struct.pack_into('<I',raw,0x4ec,0);struct.pack_into('<I',raw,0x5dc,0x87654321);raw[0x8d0:0x8d4]=bytes((17,33,65,129));result=q.run_init(entry,raw)
   calls.append(dict(context=context,entry=entry,packet_calls=q.packet_calls,instructions=result['instructions'],allocator_events=result['events'],object_sha256=hashlib.sha256(result['object']).hexdigest()))
 proof=dict(schema=1,elf_sha256=hashlib.sha256(m.data).hexdigest(),functions=records,export_inputs=pins,original_varargs_calls=calls,scope='All exported words match original ELF; call records include register and caller-stack overflow varargs omitted by the decompiler. Only allocator and fatal assertion endpoint are controlled services.')
 (HERE/'instruction_verification.json').write_text(json.dumps(proof,indent=2)+'\n');print(json.dumps(dict(functions=len(records),bytes=sum(r['bytes']for r in records),argument_cases=len(calls))))
if __name__=='__main__':main()
