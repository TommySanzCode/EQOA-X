"""Pin original SUPPORT storage operations and options blob format."""
import hashlib,importlib.util,json,re,struct
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
ADDR=[0x803550,0x8035c8,0x803858,0x803be8,0x804398,0x804528,0x8bed90,0x8bedc0,0x8beea8,0x8beed0,0x8c5ee8]
def sha(b):return hashlib.sha256(b).hexdigest()
def main():
    spec=importlib.util.spec_from_file_location('existing',ROOT/'native_prototype/frontend_runtime/options_source/recover_defaults.py')
    old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
    paths=['game_modules/CLIENT.analysis.elf','module_research/recovered_AUT/SUPPORT.REL','decompiled/client_engine/decompiled.c','game_modules/CLIENT.analysis.patches.json']
    sources={p:(ROOT/p).read_bytes() for p in paths};elf=sources[paths[0]];support=sources[paths[1]]
    patches={(p['module'],p['source_offset']):p for p in json.loads(sources[paths[3]])}
    text=sources[paths[2]].decode();heads=list(re.finditer(r'/\* ===== ([0-9a-f]{8}) (.*?) ===== \*/',text))
    bodies={int(m[1],16):text[m.start():heads[i+1].start() if i+1<len(heads) else len(text)] for i,m in enumerate(heads)}
    sizes={int(c[0],16):int(c[2]) for c in [r.split('\t') for r in (ROOT/'decompiled/client_engine/functions.tsv').read_text().splitlines()[1:]]}
    seg=old.loads(elf);records=[]
    for va in ADDR:
        n=sizes[va];off=va-0x800000;raw=support[off:off+n];_,norm=old.at_va(elf,seg,va,n);pr=[]
        for i in range(0,n,4):
            original=struct.unpack_from('<I',raw,i)[0];p=patches.get(('SUPPORT',off+i));expected=original
            if p:assert p['old_word']==original;expected=p['new_word'];pr.append(p)
            assert struct.unpack_from('<I',norm,i)[0]==expected
        (HERE/f'{va:08x}.c').write_text(bodies[va],encoding='utf-8')
        (HERE/f'{va:08x}.original_mips.bin').write_bytes(raw)
        records.append({'address':hex(va),'source_offset':hex(off),'bytes':n,'original_sha256':sha(raw),'relocations':pr})
    _,filename=old.at_va(elf,seg,0x909448,32)
    report={'inputs':{p:sha(b) for p,b in sources.items()},'functions':records,'words_checked':sum(r['bytes']//4 for r in records),'relocations_checked':sum(len(r['relocations']) for r in records),'mismatches':0,'options_filename':filename.split(b'\0')[0].decode(),'original_executed':False}
    (HERE/'source_evidence.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k not in ('inputs','functions')}))
if __name__=='__main__':main()
