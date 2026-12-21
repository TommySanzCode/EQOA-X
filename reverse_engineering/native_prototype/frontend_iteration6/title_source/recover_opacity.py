"""Pin MCERR constructor/focus and window opacity functions; read-only evidence."""
import hashlib,importlib.util,json,struct
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
def sha(b):return hashlib.sha256(b).hexdigest()
def main():
    spec=importlib.util.spec_from_file_location('elf_tools',ROOT/'native_prototype/frontend_runtime/options_source/recover_defaults.py')
    h=importlib.util.module_from_spec(spec);spec.loader.exec_module(h)
    files={}
    def read(p):raw=(ROOT/p).read_bytes();files[p]=sha(raw);return raw
    raw_mc=read('module_research/recovered_AUT/MCERR.REL');raw_s=read('module_research/recovered_AUT/SUPPORT.REL')
    assert sha(raw_mc)=='17c2b7df8702c28c024d96801d85ba0a3deafadf865bf50cdb33436416e88592'
    assert sha(raw_s)=='8940ab3962f6a6ab643d061b3504e28fc656451fa03c4d639a0e9681a0900cb5'
    stem='native_prototype/front_end_fidelity/source_work/'
    elf=read(stem+'SETUP.analysis.elf');ps=json.loads(read(stem+'SETUP.analysis.patches.json'))
    old=json.loads((ROOT/'native_prototype/frontend_iteration4/storage_source/mcerr_source_evidence.json').read_text())
    assert sha(elf)==old['input_sha256']['SETUP.analysis.elf']
    patch={(p['module'],p['source_offset']):p for p in ps};records=[];programs={}
    ranges=[('MCERR',0xa00100,68),('MCERR',0xa00228,136),('MCERR',0xa03020,180),('MCERR',0xa033e0,64),
            ('SUPPORT',0x8c4b78,96),('SUPPORT',0x8c4c00,204),('SUPPORT',0x8c4f38,1720),
            ('SUPPORT',0x8c6da8,40),('SUPPORT',0x8c6e40,24),('SUPPORT',0x8c7e18,136)]
    for module,va,n in ranges:
        base=0xa00000 if module=='MCERR'else 0x800000
        raw=(raw_mc if module=='MCERR'else raw_s)[va-base:va-base+n]
        _,norm=h.at_va(elf,h.loads(elf),va,n);changes=[]
        for offset in range(0,n,4):
            word=struct.unpack_from('<I',raw,offset)[0];p=patch.get((module,va-base+offset))
            if p:assert p['old_word']==word;changes.append(p)
            assert struct.unpack_from('<I',norm,offset)[0]==(p['new_word']if p else word)
        (HERE/f'opacity_{va:08x}.original_mips.bin').write_bytes(raw)
        (HERE/f'opacity_{va:08x}.analysis_mips.bin').write_bytes(norm)
        programs[va]=norm
        records.append(dict(module=module,address=hex(va),bytes=n,original_sha256=sha(raw),analysis_sha256=sha(norm),relocations=changes))
    focus=programs[0xa00228];calls=[]
    for offset in range(0,len(focus),4):
        w=struct.unpack_from('<I',focus,offset)[0]
        if w>>26==3:calls.append(((w&0x3ffffff)<<2))
    assert calls==[0x8c6e40,0x8c4c00,0x8c6da8]
    # Exact boolean argument words establish Close(true), then Open(false).
    assert struct.unpack_from('<I',focus,0xa00248-0xa00228)[0]==0x24050001
    assert struct.unpack_from('<I',focus,0xa0029c-0xa00228)[0]==0x0000282d
    _,entry=h.at_va(elf,h.loads(elf),0xa08918+0x34,4)
    assert struct.unpack('<I',entry)[0]==0xa00228
    report=dict(inputs=files,functions=records,words_checked=sum(r['bytes']//4 for r in records),
        relocations_checked=sum(len(r['relocations'])for r in records),mismatches=0,
        focus_calls=[hex(c)for c in calls],window_subobject_offset='0x28',
        opacity_offset='0x28',target_offset='0x2c',focus_vtable_entry='0xa0894c',
        source_conclusion='Focus acquisition closes immediately, initializes, then opens gradually. Node draw Init preserves opacity/target.',
        original_hardware_executed=False)
    (HERE/'opacity_source_evidence.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:report[k]for k in['words_checked','relocations_checked','mismatches','focus_calls']}))
if __name__=='__main__':main()
