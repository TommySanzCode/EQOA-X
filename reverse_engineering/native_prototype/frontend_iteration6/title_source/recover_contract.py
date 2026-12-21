"""Pin title drawing/completion slices from the original recovered SETUP."""
import hashlib,importlib.util,json,struct
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
def sha(x):return hashlib.sha256(x).hexdigest()
def main():
    spec=importlib.util.spec_from_file_location('elf_tools',ROOT/'native_prototype/frontend_runtime/options_source/recover_defaults.py')
    h=importlib.util.module_from_spec(spec);spec.loader.exec_module(h)
    inputs={}
    def read(p):raw=(ROOT/p).read_bytes();inputs[p]=sha(raw);return raw
    rel=read('module_research/recovered_AUT/SETUP.REL')
    base='native_prototype/front_end_fidelity/source_work/'
    elf=read(base+'SETUP.analysis.elf');patches=json.loads(read(base+'SETUP.analysis.patches.json'))
    old=json.loads(read('native_prototype/frontend_next_research/source_evidence.json'))
    assert sha(rel)==old['original_rel_sha256']and sha(elf)==old['analysis_elf_sha256']
    patch={p['source_offset']:p for p in patches if p['module']=='SETUP'}
    records=[]
    for start,end in[(0x414a24,0x414b2c),(0x415140,0x4151ac)]:
        offset=start-0x400000;raw=rel[offset:offset+end-start]
        _,norm=h.at_va(elf,h.loads(elf),start,end-start);ps=[]
        for n in range(0,len(raw),4):
            before=struct.unpack_from('<I',raw,n)[0];p=patch.get(offset+n)
            if p:assert p['old_word']==before;ps.append(p)
            assert struct.unpack_from('<I',norm,n)[0]==(p['new_word']if p else before)
        (HERE/f'{start:08x}.original_mips.bin').write_bytes(raw)
        (HERE/f'{start:08x}.analysis_mips.bin').write_bytes(norm)
        records.append(dict(address=hex(start),end_exclusive=hex(end),bytes=len(raw),original_sha256=sha(raw),analysis_sha256=sha(norm),relocations=ps))
    report=dict(inputs=inputs,slices=records,words_checked=sum(r['bytes']//4 for r in records),
        relocations_checked=sum(len(r['relocations'])for r in records),mismatches=0,original_hardware_executed=False)
    (HERE/'source_evidence.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:report[k]for k in['words_checked','relocations_checked','mismatches']}))
if __name__=='__main__':main()
