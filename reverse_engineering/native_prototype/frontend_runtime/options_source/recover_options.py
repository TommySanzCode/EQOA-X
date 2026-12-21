"""Recover original Options evidence into this new folder; never execute game code."""
from pathlib import Path
import hashlib,json,re,struct

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
OLD=ROOT/'native_prototype/front_end_fidelity'
ADDRESSES=[0xeb88,0xedf0,0xef48,0xf100,0xf1f0,0xf2d8,0xf3d0,0xf460,0xf4c8,
           0xfa18,0xfca0,0xfd90,0xfd98,0x100d0,0x10160,0x10248,0x10530,0x10840,
           0x10a28,0x10a78,0x10dc0,0x110d0,0x11580]
def sha(data):return hashlib.sha256(data).hexdigest()
def main():
    raw_path=ROOT/'module_research/recovered_AUT/SETUP.REL'
    elf_path=OLD/'source_work/SETUP.analysis.elf'
    raw=raw_path.read_bytes();elf=elf_path.read_bytes()
    assert sha(raw)=='f47cf53e305c1c0c75f0d0a252494cae11c34ce271128885f49c9ed04d3e980f'
    assert sha(elf)=='f79403aca9e86e6e77d91f46ae9d73ecc91485eafa5d0c10843c0f7b0ab9191f'
    cp=OLD/'source_work/decompiled_callbacks/decompiled.c';source=cp.read_text(encoding='utf-8')
    assert sha(cp.read_bytes())=='19f174e5b52ef83f0253819dc0ab9bdbe4d5798c461eec514a8a157e72ccd891'
    headers=list(re.finditer(r'/\* ===== ([0-9a-f]{8}) (.*?) ===== \*/',source))
    blocks={int(m[1],16):source[m.start():headers[i+1].start() if i+1<len(headers) else len(source)] for i,m in enumerate(headers)}
    funcs={}
    for row in (OLD/'source_work/decompiled_callbacks/functions.tsv').read_text().splitlines()[1:]:
        c=row.split('\t');funcs[int(c[0],16)]=int(c[2])
    patches=json.loads((OLD/'source_work/SETUP.analysis.patches.json').read_text())
    patch={p['source_offset']:p for p in patches if p['module']=='SETUP'}
    phoff=struct.unpack_from('<I',elf,28)[0];phsize,phcount=struct.unpack_from('<HH',elf,42)
    loads=[struct.unpack_from('<8I',elf,phoff+i*phsize) for i in range(phcount)]
    seg=next(s for s in loads if s[0]==1 and s[2]==0x400000)
    records=[];words=0;relocations=0;focus=[]
    instruction_lines=(OLD/'source_work/decompiled_callbacks/instructions.tsv').read_text().splitlines()
    instruction_out=[instruction_lines[0]]
    selected=set()
    word_ids=set()
    for off in ADDRESSES:
        address=0x400000+off;count=funcs[address]
        body=blocks[address];focus.append(body)
        for match in re.finditer(r'VIStringTable::GetString\s*\(.*?,(0x[0-9a-f]+|[0-9]+),',body,re.S):word_ids.add(int(match[1],0))
        normalized=[];relocs=[]
        for at in range(off,off+count,4):
            original=struct.unpack_from('<I',raw,at)[0];expected=original
            if at in patch:
                p=patch[at];assert original==p['old_word'];expected=p['new_word'];relocs.append(p)
            actual=struct.unpack_from('<I',elf,seg[1]+at)[0];assert actual==expected
            normalized.append(original);selected.add(0x400000+at)
        words+=len(normalized);relocations+=len(relocs)
        original_bytes=raw[off:off+count]
        (HERE/f'{off:05x}.original_mips.bin').write_bytes(original_bytes)
        records.append({'rel_offset':hex(off),'analysis_address':hex(address),'bytes':count,
                        'original_sha256':sha(original_bytes),'original_words':[f'{w:08x}' for w in normalized],
                        'relocations':relocs})
    instruction_out += [line for line in instruction_lines[1:] if int(line.split('\t')[0],16) in selected]
    (HERE/'options_focus.c').write_text('\n'.join(focus),encoding='utf-8')
    (HERE/'options_instructions.tsv').write_text('\n'.join(instruction_out)+'\n',encoding='utf-8')
    words_file=OLD/'asset_work/WORDS.original.txt'
    localized=words_file.read_text(encoding='utf-8-sig').splitlines()
    literals={hex(off):{'bytes':raw[off:off+16].hex(),'ascii_to_nul':raw[off:raw.index(0,off)].decode('ascii','replace')} for off in [0x833c8,0x833d0,0x83440,0x83448,0x83450,0x834d0,0x834d8,0x834e0,0x834e8,0x834f0]}
    report={'scope':'Original SETUP Options and its confirmation child; static source evidence only',
            'inputs':{str(raw_path.relative_to(ROOT)):sha(raw),str(elf_path.relative_to(ROOT)):sha(elf),str(cp.relative_to(ROOT)):sha(cp.read_bytes()),str(words_file.relative_to(ROOT)):sha(words_file.read_bytes())},
            'functions':records,'words_checked':words,'relocations_checked':relocations,'mismatches':0,
            'row_maxima_original':list(struct.unpack_from('<3i',raw,0x83458)),
            'literals':literals,'word_ids':{str(i):localized[i-1] for i in sorted(word_ids)},
            'limits':['Callbacks and PS2 storage/audio were not executed.','Ghidra pointer/float argument types require original instruction interpretation.']}
    (HERE/'source_evidence.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    lines=['// Generated from original WORDS.TXT by options_source/recover_options.py.',
           '#ifndef EQOA_FRONTEND_OPTIONS_WORDS_HPP','#define EQOA_FRONTEND_OPTIONS_WORDS_HPP',
           'namespace eqoa_frontend { namespace options {',
           'inline const char* original_word(int id) { switch(id) {']
    for i in sorted(word_ids):lines.append(f'case {i}: return {json.dumps(localized[i-1],ensure_ascii=True)};')
    lines+=['default:return "";','} }','} }','#endif','']
    (HERE.parent/'native/options_words.hpp').write_text('\n'.join(lines),encoding='utf-8')
    print(json.dumps({'functions':len(records),'words_checked':words,'relocations_checked':relocations,'words':report['word_ids'],'literals':literals,'row_maxima':report['row_maxima_original']}))
if __name__=='__main__':main()
