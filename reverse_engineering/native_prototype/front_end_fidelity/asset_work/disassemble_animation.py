from pathlib import Path
import json,struct,sys,zipfile
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[2]
runtime=HERE/'runtime';wheel=ROOT/'vendor/ghidra_12.1.3_PUBLIC/Ghidra/Debug/Debugger-agent-dbgeng/pypkg/dist/capstone-5.0.6-py3-none-win_amd64.whl'
if not (runtime/'capstone/__init__.py').is_file():
    with zipfile.ZipFile(wheel) as z:
        for item in z.infolist():
            if item.filename.startswith('capstone/') and not item.is_dir():
                target=(runtime/item.filename).resolve();assert target.is_relative_to(runtime.resolve())
                assert item.file_size<16*1024*1024
                target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(z.read(item))
sys.path.insert(0,str(runtime))
from capstone import Cs,CS_ARCH_MIPS,CS_MODE_MIPS64,CS_MODE_LITTLE_ENDIAN
raw=(ROOT/'module_research/recovered_AUT/SETUP.REL').read_bytes()
patches={p['source_offset']:p for p in json.loads((HERE.parent/'source_work/SETUP.analysis.patches.json').read_text()) if p['module']=='SETUP'}
cs=Cs(CS_ARCH_MIPS,CS_MODE_MIPS64|CS_MODE_LITTLE_ENDIAN)
for offset,size in ((0x53c0,3080),(0x5fc8,1672),(0x4bf8,172)):
    lines=[]
    for addr in range(offset,offset+size,4):
        word=struct.unpack_from('<I',raw,addr)[0];p=patches.get(addr)
        code=struct.pack('<I',p['new_word'] if p else word)
        ins=list(cs.disasm(code,addr+0x400000))
        op=ins[0].mnemonic+' '+ins[0].op_str if ins else 'undecoded R5900 word'
        if word>>26 in (30,31):
            op=f'R5900 {"lq" if word>>26==30 else "sq"} gpr{(word>>16)&31}, imm16=0x{word&65535:04x}(gpr{(word>>21)&31})'
        lines.append(f'{addr:06x} {word:08x} {op}'+(f' ; relocation {p["symbol"]} addend{p["addend"]}' if p else ''))
    (HERE/f'{offset:06x}_words.txt').write_text('\n'.join(lines)+'\n')
print('Wrote three annotated original-word listings.')
