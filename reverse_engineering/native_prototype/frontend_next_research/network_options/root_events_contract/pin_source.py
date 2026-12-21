"""Snapshot exact recovered event pump and the concrete helpers it executes."""
from pathlib import Path
import hashlib,importlib.util,json,struct,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
spec=importlib.util.spec_from_file_location('event_elf_reader',BASE/'initial_input_contract/source_pin.py');elf=importlib.util.module_from_spec(spec);spec.loader.exec_module(elf)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
 data=elf.original();manifest=BASE/'cursor_routing_contract/source_evidence.json';prior=json.loads(manifest.read_text());out=HERE/'source';out.mkdir(exist_ok=True);rows=[]
 for address in (0x14f668,0x14f7ac,0x1515b0,0x1516fc,0x1517e0,0x151ee8,0x151c9c,0x151524):
  record=next(r for r in prior['ranges']if r['address']==address);raw=Path(record['binary']).read_bytes()
  if sha(record['binary'])!=record['sha256']or raw!=elf.raw(data,address,len(raw)):raise ValueError('Changed original instructions')
  target=out/f'{address:08x}.bin';target.write_bytes(raw);rows.append(dict(address=address,bytes=len(raw),sha256=sha(target),path=str(target)))
 report=dict(schema=1,elf=str(elf.ELF),elf_sha256=sha(elf.ELF),original_ranges=rows,upstream_manifest=str(manifest),upstream_manifest_sha256=sha(manifest),generator_sha256=sha(Path(__file__)),scope='Exact original324-byte14f668 event pump with pointer producers, finite FIFO pop and callback-list invocation. Native integration also imports frozen original hierarchy/hit/capture words. Timer internals and final widget callback bodies are explicit service boundaries.')
 (HERE/'source_evidence.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(dict(ranges=len(rows),bytes=sum(r['bytes']for r in rows))))
if __name__=='__main__':main()
