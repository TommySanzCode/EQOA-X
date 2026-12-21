"""New SUPPORT window closure, checked against original relocation words."""
from pathlib import Path
import hashlib,importlib.util,json,re,struct
HERE=Path(__file__).resolve().parent/'window';HERE.mkdir(exist_ok=True)
ROOT=HERE.parents[3]
spec=importlib.util.spec_from_file_location('defaults',ROOT/'native_prototype/frontend_runtime/options_source/recover_defaults.py')
old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
paths=['game_modules/CLIENT.analysis.elf','module_research/recovered_AUT/SUPPORT.REL','decompiled/client_engine/decompiled.c','game_modules/CLIENT.analysis.patches.json']
sources={p:(ROOT/p).read_bytes() for p in paths};elf=sources[paths[0]];support=sources[paths[1]]
patches={(p['module'],p['source_offset']):p for p in json.loads(sources[paths[3]])}
text=sources[paths[2]].decode();heads=list(re.finditer(r'/\* ===== ([0-9a-f]{8}) (.*?) ===== \*/',text))
bodies={int(m[1],16):text[m.start():heads[i+1].start() if i+1<len(heads) else len(text)] for i,m in enumerate(heads)}
sizes={int(c[0],16):int(c[2]) for c in [r.split('\t') for r in (ROOT/'decompiled/client_engine/functions.tsv').read_text().splitlines()[1:]]}
seg=old.loads(elf);records=[]
for va in [0x8c61d0,0x8c6578,0x8c22f0]:
    n=sizes[va];off=va-0x800000;raw=support[off:off+n];_,norm=old.at_va(elf,seg,va,n);pr=[]
    for i in range(0,n,4):
        original=struct.unpack_from('<I',raw,i)[0];p=patches.get(('SUPPORT',off+i));expected=original
        if p:assert p['old_word']==original;expected=p['new_word'];pr.append(p)
        assert struct.unpack_from('<I',norm,i)[0]==expected
    (HERE/f'{va:08x}.c').write_text(bodies[va],encoding='utf-8');(HERE/f'{va:08x}.original_mips.bin').write_bytes(raw)
    records.append({'address':hex(va),'source_offset':hex(off),'bytes':n,'original_sha256':hashlib.sha256(raw).hexdigest(),'relocations':pr})
report={'inputs':{p:hashlib.sha256(b).hexdigest() for p,b in sources.items()},'functions':records,'words_checked':sum(r['bytes']//4 for r in records),'relocations_checked':sum(len(r['relocations']) for r in records),'mismatches':0,'original_executed':False}
(HERE/'source_evidence.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k not in ('inputs','functions')}))
