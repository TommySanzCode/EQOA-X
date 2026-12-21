from pathlib import Path
import hashlib,json,struct,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;M=HERE.parent;ROOT=M.parents[1]
sys.path.insert(0,str(ROOT/'native_prototype/front_end_fidelity/asset_work/runtime'))
from capstone import Cs,CS_ARCH_MIPS,CS_MODE_MIPS64,CS_MODE_LITTLE_ENDIAN
cs=Cs(CS_ARCH_MIPS,CS_MODE_MIPS64|CS_MODE_LITTLE_ENDIAN)
records=[]
for addr in (0x4898,0x4a30,0x4fd8,0x7028):
    p=M/'audio_source'/f'driver_{addr:08x}.original.bin';body=p.read_bytes()
    lines=[]
    for i in range(0,len(body),4):
        word=struct.unpack_from('<I',body,i)[0];ins=list(cs.disasm(body[i:i+4],addr+i))
        text=(ins[0].mnemonic+' '+ins[0].op_str) if ins else 'unmapped word'
        lines.append(f'{addr+i:08x} {word:08x} {text}')
    (HERE/f'audio_{addr:08x}.words.txt').write_text('\n'.join(lines)+'\n')
    records.append({'address':addr,'source':str(p.relative_to(M)),'sha256':hashlib.sha256(body).hexdigest(),'bytes':len(body)})
(HERE/'audio_review_inputs.json').write_text(json.dumps({'static_only':True,'functions':records},indent=2)+'\n')
