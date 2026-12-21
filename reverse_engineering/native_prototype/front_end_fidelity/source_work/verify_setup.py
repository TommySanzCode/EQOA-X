"""Verify new static SETUP bytes and recover original vtable relocation facts.

No original code is executed. All outputs stay in this new source_work folder.
"""
from pathlib import Path
import hashlib, importlib.util, json, struct

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
spec=importlib.util.spec_from_file_location('snr',ROOT/'module_research/inspect_snr.py')
snr=importlib.util.module_from_spec(spec);spec.loader.exec_module(snr)
raw=(ROOT/'module_research/recovered_AUT/SETUP.REL').read_bytes()
elf=(HERE/'SETUP.analysis.elf').read_bytes()
summary,symbols,relocations=snr.inspect_snr(ROOT/'module_research/recovered_AUT/SETUP.REL')
patches=json.loads((HERE/'SETUP.analysis.patches.json').read_text())
u32=lambda b,o:struct.unpack_from('<I',b,o)[0]
phoff=u32(elf,28);phsize,phcount=struct.unpack_from('<HH',elf,42)
loads=[struct.unpack_from('<8I',elf,phoff+i*phsize) for i in range(phcount)]
seg=next(s for s in loads if s[0]==1 and s[2]==0x400000)
patch_by_offset={p['source_offset']:p for p in patches if p['module']=='SETUP'}
checked=0;patched=0
for offset in range(0x100,0x17000,4):
    original=u32(raw,offset)
    p=patch_by_offset.get(offset)
    expected=original
    if p:
        assert p['old_word']==original
        expected=p['new_word'];patched+=1
    assert u32(elf,seg[1]+offset)==expected,(offset,original,expected)
    checked+=1

tables={}
for name,start,rtti in [('splash',0x83828,0x83868),('connect',0x827c0,0x82800),('options',0x83518,0x83558)]:
    records=[]
    for rel in relocations:
        if start <= rel['target'] < rtti:
            s=symbols[rel['symbol_index']]
            p=patch_by_offset[rel['target']]
            records.append({'slot_offset':hex(rel['target']-start),'relocation':rel,
                            'analysis_pointer':hex(p['new_word']),
                            'original_symbol':s['name'],
                            'original_local_offset':hex(rel['addend_candidate']) if rel['symbol_index']==0 else None})
    end=raw.index(0,rtti)
    tables[name]={'table_offset':hex(start),'rtti_offset':hex(rtti),
                  'rtti':raw[rtti:end].decode('ascii'),'slots':records}

report={'source_sha256':hashlib.sha256(raw).hexdigest(),
        'analysis_elf_sha256':hashlib.sha256(elf).hexdigest(),
        'bounded_code_window':['0x100','0x17000'],'words_checked':checked,
        'relocated_words_checked':patched,'mismatches':0,
        'tables':tables,
        'limits':['Synthetic analysis base 0x400000; bounds are scoped analysis window, not complete text boundary.',
                  'Vtable RTTI names are original bytes; callback roles require source dispatch/implementation inspection.',
                  'Verification checks original bytes and recorded relocation transformations; does not execute original code.']}
(HERE/'verified_source.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
