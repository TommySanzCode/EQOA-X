"""Pin original timer functions and copy-protection caller/control flow."""
import hashlib,importlib.util,json,re,struct,subprocess
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
SUPPORT_HASH='8940ab3962f6a6ab643d061b3504e28fc656451fa03c4d639a0e9681a0900cb5'
ELF_HASH='ea8943235f261a7598b540c63a79bc1c7a4b3003873098e441d0f7fcf92cd898'
def sha(x):return hashlib.sha256(x).hexdigest()
def main():
    helper=ROOT/'native_prototype/frontend_runtime/options_source/recover_defaults.py'
    spec=importlib.util.spec_from_file_location('elf_tools',helper)
    h=importlib.util.module_from_spec(spec);spec.loader.exec_module(h)
    inputs={}
    def read(p):
        raw=(ROOT/p).read_bytes();inputs[p]=sha(raw);return raw
    support=read('module_research/recovered_AUT/SUPPORT.REL')
    elf=read('game_modules/CLIENT.analysis.elf')
    assert sha(support)==SUPPORT_HASH and sha(elf)==ELF_HASH
    patches=json.loads(read('game_modules/CLIENT.analysis.patches.json'))
    patch={(p['module'],p['source_offset']):p for p in patches}
    decomp=read('decompiled/client_engine/decompiled.c').decode().replace('\r\n','\n')
    heads=list(re.finditer(r'/\* ===== ([0-9a-f]{8}) (.*?) ===== \*/',decomp))
    bodies={int(m[1],16):decomp[m.start():heads[n+1].start() if n+1<len(heads) else len(decomp)]for n,m in enumerate(heads)}
    records=[]
    def extract(module,base,address,size,rel,analysis,pm):
        offset=address-base;raw=rel[offset:offset+size]
        _,norm=h.at_va(analysis,h.loads(analysis),address,size)
        assert len(raw)==len(norm)==size
        changes=[]
        for n in range(0,size,4):
            old=struct.unpack_from('<I',raw,n)[0];p=pm.get((module,offset+n))
            if p:assert p['old_word']==old;changes.append(p)
            assert struct.unpack_from('<I',norm,n)[0]==(p['new_word']if p else old)
        stem=f'{address:08x}'
        (HERE/f'{stem}.original_mips.bin').write_bytes(raw)
        (HERE/f'{stem}.analysis_mips.bin').write_bytes(norm)
        records.append(dict(module=module,address=hex(address),offset=hex(offset),bytes=size,
            original_sha256=sha(raw),analysis_sha256=sha(norm),relocations=changes))
    for a,n in [(0x804700,124),(0x804780,60),(0x8047c0,52),(0x8047f8,12),(0x803738,288)]:
        extract('SUPPORT',0x800000,a,n,support,elf,patch)
        (HERE/f'{a:08x}.c').write_text(bodies[a])
    setup=read('module_research/recovered_AUT/SETUP.REL')
    old=json.loads((ROOT/'native_prototype/frontend_next_research/source_evidence.json').read_text())
    assert sha(setup)==old['original_rel_sha256']
    stem='native_prototype/front_end_fidelity/source_work/'
    setupelf=read(stem+'SETUP.analysis.elf');assert sha(setupelf)==old['analysis_elf_sha256']
    ps=json.loads(read(stem+'SETUP.analysis.patches.json'))
    extract('SETUP',0x400000,0x414a8c,72,setup,setupelf,{(p['module'],p['source_offset']):p for p in ps})
    original_main=(HERE.parent/'storage_source/00100200_frontiers_main.c').read_bytes()
    main=bodies[0x100200]
    assert main.index('"MCERR"')<main.index('"SETUP"')<main.index('VITimer::Init()')
    boot=read('extracted/SLUS_207.44')
    assert sha(boot)=='40909bc57f83be237a5dbbaef1ca935c98188fddfa4ffc715039e1d3307fdcd2'
    (HERE/'00100200_epoch.c').write_text(main)
    read('vendor/nxdk/lib/winapi/profiling.c')
    report=dict(inputs=inputs,functions=records,words_checked=sum(r['bytes']//4 for r in records),
        relocations_checked=sum(len(r['relocations']) for r in records),mismatches=0,
        source_domain='64-bit counter incremented by 2 for each delivered timer IRQ; no FPU conversion',
        timer_globals={'SystemTime':'0x90ef00','TimerMode':'0x90ef08','HandlerID':'0x90ef0c','Ready':'0x90ef10'},
        original_hardware_executed=False,xbox_adapter_installed=False)
    (HERE/'source_evidence.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:report[k]for k in ['words_checked','relocations_checked','mismatches']}))
if __name__=='__main__':main()
