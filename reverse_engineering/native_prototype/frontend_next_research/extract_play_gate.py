"""Pin original Play gate words and recover bounded source without altering releases."""
from pathlib import Path
import hashlib,json,re,struct
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
BASE=ROOT/'native_prototype/front_end_fidelity/source_work'
def sha(x):return hashlib.sha256(x).hexdigest()
def main():
    rel=(ROOT/'module_research/recovered_AUT/SETUP.REL').read_bytes()
    elf=(BASE/'SETUP.analysis.elf').read_bytes()
    patches=json.loads((BASE/'SETUP.analysis.patches.json').read_text())
    patch={p['source_offset']:p for p in patches if p['module']=='SETUP'}
    phoff=struct.unpack_from('<I',elf,28)[0];phsize,n=struct.unpack_from('<HH',elf,42)
    segments=[struct.unpack_from('<8I',elf,phoff+i*phsize) for i in range(n)]
    seg=next(s for s in segments if s[0]==1 and s[2]==0x400000)
    source=(BASE/'frontend_focus.c').read_text()
    headers=list(re.finditer(r'/\* ===== ([0-9a-f]{8}) (.*?) ===== \*/',source))
    bodies={int(m[1],16):source[m.start():headers[i+1].start() if i+1<len(headers) else len(source)] for i,m in enumerate(headers)}
    sizes={int(c[0],16):int(c[2])for line in (BASE/'decompiled/functions.tsv').read_text().splitlines()[1:] if len(c:=line.split('\t'))>=3}
    callback_source=(BASE/'decompiled_callbacks/decompiled.c').read_text()
    callback_heads=list(re.finditer(r'/\* ===== ([0-9a-f]{8}) (.*?) ===== \*/',callback_source))
    for i,m in enumerate(callback_heads):
        bodies.setdefault(int(m[1],16),callback_source[m.start():callback_heads[i+1].start()if i+1<len(callback_heads)else len(callback_source)])
    for line in (BASE/'decompiled_callbacks/functions.tsv').read_text().splitlines()[1:]:
        c=line.split('\t')
        if len(c)>=3:sizes.setdefault(int(c[0],16),int(c[2]))
    assert sizes[0x4152d8]==0x2b4 and sizes[0x415590]==0x230
    spans=[(va,sizes[va])for va in [0x4152d8,0x415590,0x4148b8,0x414fd8,0x40eb88,0x40edf0,0x40ef48,0x40f100]]
    reports=[]
    for va,size in spans:
        off=va-0x400000;raw=rel[off:off+size];normalized=elf[seg[1]+off:seg[1]+off+size]
        ps=[]
        for i in range(0,size,4):
            old=struct.unpack_from('<I',raw,i)[0];p=patch.get(off+i)
            if p:assert old==p['old_word'];ps.append(p)
            assert struct.unpack_from('<I',normalized,i)[0]==(p['new_word'] if p else old)
        (HERE/f'{va:08x}.original_mips.bin').write_bytes(raw)
        (HERE/f'{va:08x}.analysis_mips.bin').write_bytes(normalized)
        (HERE/f'{va:08x}.analysis.c').write_text(bodies[va])
        reports.append(dict(va=hex(va),rel_offset=hex(off),size=size,original_sha256=sha(raw),analysis_sha256=sha(normalized),relocations=ps))
    rows=[]
    for line in (BASE/'decompiled_callbacks/instructions.tsv').read_text().splitlines():
        try:va=int(line.split('\t')[0],16)
        except ValueError:continue
        if any(start<=va<start+size for start,size in spans):rows.append(line)
    (HERE/'play_instructions.tsv').write_text('\n'.join(rows)+'\n')
    report=dict(original_rel_sha256=sha(rel),analysis_elf_sha256=sha(elf),decompilation_sha256=sha(source.encode()),callbacks_decompilation_sha256=sha(callback_source.encode()),
        functions=reports,words_checked=sum(s//4 for _,s in spans),mismatches=0,
        separator_original_hex=rel[0x837e8:0x837f0].hex(),original_execution=False)
    (HERE/'source_evidence.json').write_text(json.dumps(report,indent=2)+'\n')
    word_source=(ROOT/'native_prototype/front_end_fidelity/asset_work/WORDS.original.txt').read_bytes()
    word_lines=word_source.decode('utf-8-sig').splitlines()
    words={k:word_lines[k-1]for k in [0x2ff,0x30f,0x326,0x3d8,0x6ee]}
    (HERE/'play_words.hpp').write_text('// Original disc word table; see words_evidence.json.\n#pragma once\nnamespace eqoa_frontend { namespace play {\ninline const char* original_word(unsigned id){switch(id){\n'+''.join('case '+hex(k)+':return '+json.dumps(v)+';\n'for k,v in words.items())+'default:return "";}}\n}}\n')
    (HERE/'words_evidence.json').write_text(json.dumps(dict(source_sha256=sha(word_source),words=words),indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k!='functions'}))
if __name__=='__main__':main()
