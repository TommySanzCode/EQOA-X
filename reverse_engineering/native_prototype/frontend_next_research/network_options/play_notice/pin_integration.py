"""Pin the reviewed parent, startup and child traversal integration boundaries."""
from pathlib import Path
import json,struct
from pin_source import HERE,ROOT,sha,save,va,extract_bodies
def main():
    inputs={};rows=[]
    def read(path):b=(ROOT/path).read_bytes();inputs[path]=sha(b);return b
    setup={}
    for p in('decompiled_callbacks/decompiled.c','decompiled/decompiled.c','frontend_focus.c'):
        for a,b in extract_bodies(read('native_prototype/front_end_fidelity/source_work/'+p).decode()).items():setup.setdefault(a,b)
    support=extract_bodies(read('decompiled/client_engine/decompiled.c').decode())
    groups=[('SETUP',0x400000,'native_prototype/front_end_fidelity/source_work/SETUP.analysis.elf','native_prototype/front_end_fidelity/source_work/SETUP.analysis.patches.json',
             'native_prototype/front_end_fidelity/source_work/decompiled_callbacks/functions.tsv',setup,[0x409520,0x409748,0x40c368,0x40c6c0,0x410840,0x414770,0x4148b8]),
            ('SUPPORT',0x800000,'game_modules/CLIENT.analysis.elf','game_modules/CLIENT.analysis.patches.json','decompiled/client_engine/functions.tsv',support,[0x8c7c38,0x8c7cc0,0x8c7ec0,0x8c7f20,0x8c84f8])]
    primary=json.loads((HERE/'source_evidence.json').read_text())
    for module,base,ep,pp,sp,bodies,addresses in groups:
        raw=read(f'module_research/recovered_AUT/{module}.REL');assert sha(raw)==primary['inputs'][f'module_research/recovered_AUT/{module}.REL']
        elf=read(ep);assert sha(elf)==primary['inputs'][ep]
        patches={p['source_offset']:p for p in json.loads(read(pp))if p['module']==module}
        sizes={int(c[0],16):int(c[2])for line in read(sp).decode().splitlines()[1:]if len(c:=line.split('\t'))>2}
        for a in addresses:
            n=sizes[a];old=raw[a-base:a-base+n];norm=va(elf,a,n);changes=[]
            for i in range(0,n,4):
                word=struct.unpack_from('<I',old,i)[0];p=patches.get(a-base+i)
                if p:assert p['old_word']==word;word=p['new_word'];changes.append(p)
                assert struct.unpack_from('<I',norm,i)[0]==word
            save(HERE/'source'/f'{a:08x}.original.bin',old);save(HERE/'source'/f'{a:08x}.analysis.bin',norm);save(HERE/'source'/f'{a:08x}.c',bodies[f'{a:08x}'])
            rows.append(dict(module=module,address=a,bytes=n,original_sha256=sha(old),analysis_sha256=sha(norm),relocations=changes))
    for p in('mcerr_source_evidence.json','00a002c0.original_mips.bin','00a002c0.c'):
        read('native_prototype/frontend_iteration4/storage_source/'+p)
    raw=read('module_research/recovered_AUT/MCERR.REL');old=(ROOT/'native_prototype/frontend_iteration4/storage_source/00a002c0.original_mips.bin').read_bytes()
    assert raw[0x2c0:0x2c0+len(old)]==old
    save(HERE/'source'/'00a002c0.original.bin',old);save(HERE/'source'/'00a002c0.c',(ROOT/'native_prototype/frontend_iteration4/storage_source/00a002c0.c').read_bytes())
    save(HERE/'integration_source_evidence.json',json.dumps(dict(inputs=inputs,functions=rows,mcerr_completion_sha256=sha(old),mismatches=0,
        scope='Static call/order evidence for window margins and parent/child ownership; no new original runtime execution claim.'),indent=2)+'\n')
    print(json.dumps({'functions':len(rows),'mcerr_completion_bytes':len(old),'mismatches':0}))
if __name__=='__main__':main()
