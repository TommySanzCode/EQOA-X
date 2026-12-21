"""Pin Frontiers BGM control and original IOP streaming instructions. Read only inputs."""
import csv,hashlib,importlib.util,json,re,struct
from pathlib import Path
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[2]
SUPPORT=[0x8b68d8,0x8b6d48,0x8b7288,0x8b72b8,0x8b7320,0x8b7368,0x8b7378,0x8b7380,0x8b7388,0x8b7560,0x8b9420,0x8b9490,
         0x8ba918,0x8ba970,0x8ba9a8,0x8ba9f0,0x8bab58,0x8bad00,0x8bad90,0x8bae20,0x8baf18]
IOP=[0,0x198,0x2a0,0x408,0x4e0,0x530,0x614,0xbb0,0xc4c,0xc90,0xe34,0xf8c,0x1134,0x13dc,0x1528,0x17a4,0x1c5c]
def sha(raw):return hashlib.sha256(raw).hexdigest()
def bodies(path):
    text=path.read_text();heads=list(re.finditer(r'/\* ===== ([0-9a-f]{8}) (.*?) ===== \*/',text))
    return {int(m[1],16):text[m.start():heads[i+1].start() if i+1<len(heads) else len(text)]for i,m in enumerate(heads)}
def sizes(path):return {int(x['address'],16):int(x['body_bytes'])for x in csv.DictReader(path.open(),delimiter='\t')}
def main():
    out=HERE/'source';out.mkdir(exist_ok=True);inputs={};records=[]
    def read(name):
        raw=(ROOT/name).read_bytes();inputs[name]=sha(raw);return raw
    sup=read('module_research/recovered_AUT/SUPPORT.REL');elf=read('game_modules/CLIENT.analysis.elf')
    assert sha(sup)=='8940ab3962f6a6ab643d061b3504e28fc656451fa03c4d639a0e9681a0900cb5'
    assert sha(elf)=='ea8943235f261a7598b540c63a79bc1c7a4b3003873098e441d0f7fcf92cd898'
    patch=json.loads(read('game_modules/CLIENT.analysis.patches.json'));patch={(p['module'],p['source_offset']):p for p in patch}
    helper=ROOT/'native_prototype/frontend_runtime/options_source/recover_defaults.py'
    spec=importlib.util.spec_from_file_location('elf_extract',helper);h=importlib.util.module_from_spec(spec);spec.loader.exec_module(h)
    def extract(module,base,address,count,rel,analysis,patches):
        off=address-base;raw=rel[off:off+count];_,norm=h.at_va(analysis,h.loads(analysis),address,count);changes=[]
        assert len(raw)==len(norm)==count
        for i in range(0,count,4):
            old=struct.unpack_from('<I',raw,i)[0];p=patches.get((module,off+i));expected=old
            if p:assert old==p['old_word'];changes.append(p);expected=p['new_word']
            assert struct.unpack_from('<I',norm,i)[0]==expected,(hex(address+i),p)
        stem=module.lower()+f'_{address:08x}'
        (out/(stem+'.original.bin')).write_bytes(raw);(out/(stem+'.analysis.bin')).write_bytes(norm)
        records.append(dict(module=module,address=hex(address),bytes=count,original_sha256=sha(raw),analysis_sha256=sha(norm),relocations=changes,stem=stem))
    b=bodies(ROOT/'decompiled/client_engine/decompiled.c');s=sizes(ROOT/'decompiled/client_engine/functions.tsv')
    for a in SUPPORT:
        extract('SUPPORT',0x800000,a,s[a],sup,elf,patch)
        (out/f'support_{a:08x}.c').write_text(b[a])
    _,fmt=h.at_va(elf,h.loads(elf),0x908328,24);assert fmt.split(b'\0')[0]==b'bgm\\battle%02d.bgm'
    (out/'battle_name_format.bin').write_bytes(fmt)
    setup=read('module_research/recovered_AUT/SETUP.REL');setupelf=read('native_prototype/front_end_fidelity/source_work/SETUP.analysis.elf')
    ps=json.loads(read('native_prototype/front_end_fidelity/source_work/SETUP.analysis.patches.json'));ps={(p['module'],p['source_offset']):p for p in ps}
    old=json.loads(read('native_prototype/frontend_runtime/options_source/source_evidence.json'))
    assert old['inputs']['module_research\\recovered_AUT\\SETUP.REL']==sha(setup)
    for f in old['functions']:
        if any('VIBattleMusic' in r['symbol']for r in f['relocations']):extract('SETUP',0x400000,int(f['analysis_address'],16),f['bytes'],setup,setupelf,ps)
    driver=read('extracted/MODULES2/SNDDRV.IRX');assert sha(driver)=='5e0c4b405af26c8dff2a249515037ac87d80bbaad38a88431b74ceea47ddf330'
    d=ROOT/'native_prototype/frontend_iteration5/audio_source/decompiled';db=bodies(d/'decompiled.c');ds=sizes(d/'functions.tsv')
    instructions={int(x['address'],16):x for x in csv.DictReader((d/'instructions.tsv').open(),delimiter='\t')}
    for a in IOP:
        n=ds[a];raw=driver[0xa0+a:0xa0+a+n];checked=0
        for pc in range(a,a+n,4):
            if pc in instructions:assert bytes.fromhex(instructions[pc]['bytes'])==driver[0xa0+pc:0xa4+pc];checked+=1
        stem=f'iop_{a:08x}';(out/(stem+'.original.bin')).write_bytes(raw);(out/(stem+'.c')).write_text(db[a])
        records.append(dict(module='SNDDRV',address=hex(a),bytes=n,original_sha256=sha(raw),checked_words=checked,stem=stem))
    sdata=driver[0x112a0:0x112e8];assert struct.unpack_from('<II',sdata,8)==(0x2d,0x2f)
    (out/'iop_sdata.bin').write_bytes(sdata)
    # Import stubs are original j ra + ordinal words, matched to the actual libsd import header.
    imports=[(0x8ec8,5,'sceSdSetParam'),(0x8ed8,7,'sceSdSetSwitch'),(0x8ee0,9,'sceSdSetAddr'),
             (0x8ee8,10,'sceSdGetAddr'),(0x8ef8,17,'sceSdVoiceTrans'),(0x8f00,19,'sceSdVoiceTransStatus')]
    for a,ordinal,name in imports:assert struct.unpack_from('<II',driver,0xa0+a)==(0x03e00008,0x24000000|ordinal),(a,name)
    report=dict(inputs=inputs,functions=records,words=sum(r['bytes']//4 for r in records),
                relocated_words=sum(len(r.get('relocations',[]))for r in records),
                iop_instruction_words=sum(r.get('checked_words',0)for r in records),mismatches=0,
                original_sdata_sha256=sha(sdata),battle_format=fmt.split(b'\0')[0].decode(),
                iop_imports=[dict(address=hex(a),ordinal=o,name=n)for a,o,n in imports],
                hardware_execution=False,limits=['IOP zero-base analysis has known relocation-loader warnings; selected instruction bytes checked directly against original IRX.',
                'Pseudocode names/types are inferred and not original source. A register/FPU comparison does not establish PS2 audio waveform equivalence.'])
    (out/'evidence.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:report[k]for k in ('words','relocated_words','iop_instruction_words','mismatches')}))
if __name__=='__main__':main()
