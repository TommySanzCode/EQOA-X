from pathlib import Path
import hashlib,importlib.util,json,re,struct
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
def sha(b):return hashlib.sha256(b).hexdigest()
def main():
    spec=importlib.util.spec_from_file_location('old',ROOT/'native_prototype/frontend_runtime/options_source/recover_defaults.py');old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
    base=ROOT/'native_prototype/front_end_fidelity/source_work';raw=(ROOT/'module_research/recovered_AUT/SETUP.REL').read_bytes();elf=(base/'SETUP.analysis.elf').read_bytes()
    source=(base/'decompiled_callbacks/decompiled.c').read_text();heads=list(re.finditer(r'/\* ===== ([0-9a-f]{8}) (.*?) ===== \*/',source))
    bodies={int(m[1],16):source[m.start():heads[i+1].start() if i+1<len(heads) else len(source)] for i,m in enumerate(heads)}
    sizes={int(c[0],16):int(c[2]) for c in [r.split('\t') for r in (base/'decompiled_callbacks/functions.tsv').read_text().splitlines()[1:]]}
    patches={(p['module'],p['source_offset']):p for p in json.loads((base/'SETUP.analysis.patches.json').read_text())};segments=old.loads(elf);records=[]
    for va in [0x404588,0x4045e0,0x404670,0x4046c0,0x404710,0x401658]:
        n=sizes[va];off=va-0x400000;original=raw[off:off+n];_,normalized=old.at_va(elf,segments,va,n);relocs=[]
        for i in range(0,n,4):
            w=struct.unpack_from('<I',original,i)[0];p=patches.get(('SETUP',off+i))
            if p:assert w==p['old_word'];w=p['new_word'];relocs.append(p)
            assert struct.unpack_from('<I',normalized,i)[0]==w
        (HERE/f'{va:08x}.c').write_text(bodies[va]);(HERE/f'{va:08x}.original_mips.bin').write_bytes(original)
        records.append({'va':hex(va),'offset':hex(off),'bytes':n,'original_sha256':sha(original),'relocations':relocs})
    r={'inputs':{'SETUP.REL':sha(raw),'SETUP.analysis.elf':sha(elf),'decompiled.c':sha((base/'decompiled_callbacks/decompiled.c').read_bytes())},'functions':records,'words_checked':sum(r['bytes']//4 for r in records),'relocations_checked':sum(len(r['relocations']) for r in records),'mismatches':0,'original_execution':False}
    (HERE/'source_evidence.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps({k:v for k,v in r.items() if k not in ['inputs','functions']}))
if __name__=='__main__':main()
