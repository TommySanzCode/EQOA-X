"""Pin original static callback/default rows without applying class inheritance."""
from pathlib import Path
import hashlib,json,struct,sys
sys.dont_write_bytecode=True
from source_pin import elf,sha
HERE=Path(__file__).resolve().parent
def main():
 data=elf.original();word=lambda a:struct.unpack('<I',elf.raw(data,a,4))[0]
 rows=[]
 for address in range(0x1c2550,0x1c2550+43*20,20):
  row=struct.unpack('<5I',elf.raw(data,address,20))
  if row[3]in(0x5f8,0x5fc,0x610,0x618):rows.append(dict(address=address,words=list(row),default_hex=elf.raw(data,row[4],row[1]).hex()))
 spans=[]
 for address,size in [(0x1c28b0,0x180),(0x1c2bb0,0x180),(0x1c4208,0x180),(0x1c2550,43*20)]:
  raw=elf.raw(data,address,size);spans.append(dict(address=address,bytes=size,sha256=hashlib.sha256(raw).hexdigest(),raw_hex=raw.hex()))
 output=dict(elf=str(elf.ELF),elf_sha256=sha(elf.ELF),property_rows=rows,core_event=word(0x1c28b0+0xbc),core_hit=word(0x1c28b0+0xd8),composite_parent=word(0x1c2bb0),composite_event=word(0x1c2bb0+0xbc),composite_hit_sentinel=word(0x1c2bb0+0xd8),button_base_event_sentinel=word(0x1c42c4),data=spans,generator_sha256=sha(Path(__file__)),scope='Static original property/default metadata only; runtime class-inheritance callback resolution remains supplied by the caller.')
 (HERE/'metadata_evidence.json').write_text(json.dumps(output,indent=2)+'\n')
if __name__=='__main__':main()
