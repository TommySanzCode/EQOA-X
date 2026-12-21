"""Pin original MCERR text/templates and draw functions for the FRT6 adapter."""
from pathlib import Path
import hashlib,json
HERE=Path(__file__).resolve().parent
PROJECT=HERE.parent
RE=PROJECT.parents[1]
def sha(b):return hashlib.sha256(b).hexdigest()
def main():
    raw=(RE/'module_research/recovered_AUT/MCERR.REL').read_bytes()
    contract=json.loads((RE/'native_prototype/frontend_next_research/NODE30_CONTRACT.json').read_text())
    assert sha(raw)==contract['original_mc_rel_sha256']
    words_path=RE/'native_prototype/front_end_fidelity/asset_work/WORDS.original.txt'
    words=words_path.read_text(encoding='utf-8-sig').splitlines()
    source=RE/'native_prototype/frontend_iteration4/storage_source'
    evidence=json.loads((source/'mcerr_source_evidence.json').read_text())
    assert sha(words_path.read_bytes())==evidence['input_sha256']['WORDS.original.txt']
    funcs={int(r['va'],16):r for r in evidence['functions']}
    required=[int(n['analysis_va'],16)for n in contract['nodes']]+[0xa02e18]
    pins={}
    for va in required:
        row=funcs[va];off=int(row['offset'],16);b=raw[off:off+row['bytes']]
        assert sha(b)==row['original_sha256']
        assert b==(source/f'{va:08x}.original_mips.bin').read_bytes()
        pins[hex(va)]={'bytes':len(b),'sha256':sha(b),'decompilation_sha256':sha((source/f'{va:08x}.c').read_bytes())}
    literals={0x8860:b'%S\n\n%S\0',0x8898:b'%S\n\n%S\n\n%S\0',0x8908:b'|q\0',0x8910:b'|w\0'}
    for off,value in literals.items():assert raw[off:off+len(value)]==value
    ids=[0x15,0x16,0x2f1,0x312,0x380,0x3b5,0x3b7,0x3bc,0x3bd,0x3be,0x3bf,0x3c0,0x3c4,0x3c5,0x3c7,0x3c8,0x3cd,0x3ce,0x65a,0x686,0x709,0x70a,0x70b]
    assert all(all(ord(c)<128 for c in words[i-1])for i in ids)
    out=PROJECT/'native/generated/startup_memory_words.hpp'
    lines=['// Exact English disc dictionary; tests/recover_startup_view.py pins provenance.','#pragma once','namespace eqoa_frontend { namespace startup_memory {','inline const char* generated_startup_word(int id){switch(id){']
    lines += [f'case {hex(i)}:return {json.dumps(words[i-1])};'for i in ids]
    lines+=['default:return "";}}','}}','']
    out.write_text('\n'.join(lines))
    report={'original_mc_rel_sha256':sha(raw),'dictionary_sha256':sha(words_path.read_bytes()),'functions':pins,'literals':{hex(k):v.decode('ascii')for k,v in literals.items()},'word_ids':{hex(i):words[i-1]for i in ids},'generated_sha256':sha(out.read_bytes()),'original_execution':False,'target_execution':False}
    (HERE/'startup_view_source.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({'functions':len(pins),'words':len(ids),'generated_sha256':report['generated_sha256']}))
if __name__=='__main__':main()
