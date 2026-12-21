"""Pin original class globals used by the bounded single-root hierarchy."""
from pathlib import Path
import hashlib,json,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;FROZEN=HERE.parent/'hit_dispatch_contract';sys.path.insert(0,str(FROZEN))
from source_pin import elf,sha
def main():
 original=elf.original();rows=[]
 for address,target,name in [(0x502ee8,0x1c2bb0,'stComposite'),(0x502ed4,0x1c2a20,'stApplicationShell')]:
  pointer=elf.raw(original,address,4);label=elf.raw(original,target+4,60)
  if int.from_bytes(pointer,'little')!=target or label.split(b'\0')[0].decode('ascii')!=name:raise ValueError('Original class differs')
  rows.append(dict(global_address=address,global_bytes=pointer.hex(),class_address=target,class_name=name,name_bytes=label.hex()))
 result=dict(elf=str(elf.ELF),elf_sha256=sha(elf.ELF),frozen_source_handoff=str(FROZEN/'handoff.json'),frozen_source_handoff_sha256=sha(FROZEN/'handoff.json'),classes=rows,generator_sha256=sha(Path(__file__)),scope='Original class globals; actual generic class registration remains external.')
 (HERE/'source_context.json').write_text(json.dumps(result,indent=2)+'\n')
if __name__=='__main__':main()
