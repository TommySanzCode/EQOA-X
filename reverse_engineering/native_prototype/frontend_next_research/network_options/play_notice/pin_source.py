"""Recover and pin the existing original SETUP notice and SUPPORT callees."""
from pathlib import Path
import hashlib,json,re,struct,sys
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[3]
sys.path.insert(0,str(HERE.parent))
from inspect_source import bodies as setup_bodies
def sha(b):return hashlib.sha256(b).hexdigest()
def save(p,b):
    if isinstance(b,str):b=b.encode()
    if p.exists():assert p.read_bytes()==b,f'Preserve source evidence: {p}'
    else:p.write_bytes(b)
def va(raw,a,n):
    off=struct.unpack_from('<I',raw,32)[0];size,count=struct.unpack_from('<HH',raw,46)
    for i in range(count):
        s=struct.unpack_from('<10I',raw,off+i*size)
        if s[1]!=8 and s[3]<=a and a+n<=s[3]+s[5]:return raw[s[4]+a-s[3]:s[4]+a-s[3]+n]
    raise ValueError(hex(a))
def extract_bodies(text):
    heads=list(re.finditer(r'/\* ===== ([0-9a-f]{8}) (.*?) ===== \*/',text))
    return {m[1]:text[m.start():heads[i+1].start()if i+1<len(heads)else len(text)]for i,m in enumerate(heads)}
def main():
    out=HERE/'source';out.mkdir(exist_ok=True);inputs={};functions=[]
    def read(p):
        b=(ROOT/p).read_bytes();inputs[p]=sha(b);return b
    cfg=[('SETUP',0x400000,'native_prototype/front_end_fidelity/source_work/SETUP.analysis.elf',
          'native_prototype/front_end_fidelity/source_work/SETUP.analysis.patches.json',
          'native_prototype/front_end_fidelity/source_work/decompiled_callbacks/functions.tsv',
          [0x40ead8,0x40eb70,0x40eb80,0x40eb88,0x40edf0,0x40ef48,0x40f100,0x40f1f0,0x414fd8,0x4152d8]),
         ('SUPPORT',0x800000,'game_modules/CLIENT.analysis.elf','game_modules/CLIENT.analysis.patches.json',
          'decompiled/client_engine/functions.tsv',
          [0x809470,0x809668,0x809710,0x809798,0x8c4b78,0x8c4c00,0x8c4e78,0x8c4f38,
           0x8c5628,0x8c5ee8,0x8c6da8,0x8c6e40,0x8c7e18])]
    setup={}
    for p in ('decompiled_callbacks/decompiled.c','decompiled/decompiled.c','frontend_focus.c'):
        for a,b in extract_bodies(read('native_prototype/front_end_fidelity/source_work/'+p).decode()).items():setup.setdefault(a,b)
    support=extract_bodies(read('decompiled/client_engine/decompiled.c').decode())
    for module,base,ep,pp,sp,addresses in cfg:
        raw=read(f'module_research/recovered_AUT/{module}.REL');elf=read(ep)
        prior=json.loads(read('native_prototype/frontend_next_research/source_evidence.json')) if module=='SETUP'else None
        assert sha(raw)==(prior['original_rel_sha256']if prior else '8940ab3962f6a6ab643d061b3504e28fc656451fa03c4d639a0e9681a0900cb5')
        if prior:assert sha(elf)==prior['analysis_elf_sha256']
        patches={p['source_offset']:p for p in json.loads(read(pp))if p['module']==module}
        sizes={int(c[0],16):int(c[2])for line in read(sp).decode().splitlines()[1:]if len(c:=line.split('\t'))>2}
        for a in addresses:
            n=sizes[a];old=raw[a-base:a-base+n];norm=va(elf,a,n);changes=[]
            for i in range(0,n,4):
                word=struct.unpack_from('<I',old,i)[0];p=patches.get(a-base+i)
                if p:assert p['old_word']==word;word=p['new_word'];changes.append(p)
                assert struct.unpack_from('<I',norm,i)[0]==word
            stem=f'{a:08x}';body=(setup if module=='SETUP'else support)[stem]
            save(out/(stem+'.original.bin'),old);save(out/(stem+'.analysis.bin'),norm);save(out/(stem+'.c'),body)
            functions.append(dict(module=module,address=a,bytes=n,original_sha256=sha(old),analysis_sha256=sha(norm),pseudocode_sha256=sha(body.encode()),relocations=changes))
        if module=='SETUP':
            prefix=raw[0x833c8:0x833cb];suffix=raw[0x833d0:0x833d3]
            assert prefix==b'|q\0' and suffix==b'|w\0'
    words=read('native_prototype/front_end_fidelity/asset_work/WORDS.original.txt').decode('utf-8-sig').splitlines()
    selected={hex(i):words[i-1]for i in (0x2ff,0x30f,0x312)}
    report=dict(inputs=inputs,functions=functions,original_words=selected,footer_prefix=prefix.decode()[:-1],footer_suffix=suffix.decode()[:-1],
                checked_words=sum(f['bytes']//4 for f in functions),mismatches=0,
                scope='Original relocated instructions and analysis; no PS2 runtime, renderer or networking is executed.')
    save(HERE/'source_evidence.json',json.dumps(report,indent=2)+'\n')
    # Ghidra body_bytes counts its address set, not the contiguous span. The
    # UTF16 concat epilogue delay slot lies four bytes beyond that count.
    a=0x809790;n=4;raw=(ROOT/'module_research/recovered_AUT/SUPPORT.REL').read_bytes()
    elf=(ROOT/'game_modules/CLIENT.analysis.elf').read_bytes();old=raw[a-0x800000:a-0x800000+n];norm=va(elf,a,n)
    assert old==norm and struct.unpack('<I',norm)[0]==0x27bd0040
    save(out/f'{a:08x}.analysis.bin',norm);save(out/f'{a:08x}.original.bin',old)
    save(HERE/'source_ranges.json',json.dumps(dict(extra_spans=[dict(address=a,bytes=n,sha256=sha(norm))],
        reason='Original0x809710 strcat16 JR delay-slot epilogue, excluded by Ghidra body_bytes address-set count.',
        primary_source_sha256=sha((HERE/'source_evidence.json').read_bytes())),indent=2)+'\n')
    print(json.dumps(dict(functions=len(functions),checked_words=report['checked_words'],words=selected)))
if __name__=='__main__':main()
