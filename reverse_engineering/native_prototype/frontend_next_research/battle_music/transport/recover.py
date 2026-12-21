"""Pin complete original sound transport function extents and dispatch tables."""
import csv,hashlib,importlib.util,json,struct,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[3]
sys.path.insert(0,str(HERE.parent))
from recover_waveform import bodies
def sha(b):return hashlib.sha256(b).hexdigest()
def main():
    out=HERE/'source';out.mkdir(exist_ok=True);inputs={};rows=[]
    def read(p):b=(ROOT/p).read_bytes();inputs[p]=sha(b);return b
    sup=read('module_research/recovered_AUT/SUPPORT.REL');client=read('game_modules/CLIENT.analysis.elf')
    assert sha(sup)=='8940ab3962f6a6ab643d061b3504e28fc656451fa03c4d639a0e9681a0900cb5'
    assert sha(client)=='ea8943235f261a7598b540c63a79bc1c7a4b3003873098e441d0f7fcf92cd898'
    helper=ROOT/'native_prototype/frontend_runtime/options_source/recover_defaults.py'
    spec=importlib.util.spec_from_file_location('extract',helper);h=importlib.util.module_from_spec(spec);spec.loader.exec_module(h)
    patches=json.loads(read('game_modules/CLIENT.analysis.patches.json'));patch={(r['module'],r['source_offset']):r for r in patches}
    decomp=bodies(ROOT/'decompiled/client_engine/decompiled.c')
    def save(module,a,end,raw,norm,ps,checked=0):
        stem=module.lower()+f'_{a:08x}';(out/(stem+'.original.bin')).write_bytes(raw);(out/(stem+'.analysis.bin')).write_bytes(norm)
        rows.append(dict(module=module,address=a,end=end,original_sha256=sha(raw),analysis_sha256=sha(norm),relocations=ps,checked_instructions=checked,stem=stem))
        return stem
    for a,end in[(0x8b6d48,0x8b7030),(0x8b7388,0x8b7560),(0x8b93c8,0x8b9420),(0x8b9420,0x8b9490),(0x8b9490,0x8b9538),(0x8b9538,0x8b9588)]:
        raw=sup[a-0x800000:end-0x800000];_,norm=h.at_va(client,h.loads(client),a,end-a);ps=[]
        for off in range(0,len(raw),4):
            word=struct.unpack_from('<I',raw,off)[0];p=patch.get(('SUPPORT',a-0x800000+off));expected=word
            if p:assert p['old_word']==word;expected=p['new_word'];ps.append(p)
            assert struct.unpack_from('<I',norm,off)[0]==expected
        stem=save('SUPPORT',a,end,raw,norm,ps);(out/(stem+'.c')).write_text(decomp[a])
    boot=read('extracted/SLUS_207.44');assert sha(boot)=='40909bc57f83be237a5dbbaef1ca935c98188fddfa4ffc715039e1d3307fdcd2'
    for a,end in[(0x13f088,0x13f278),(0x13f278,0x13f2b8)]:
        _,raw=h.at_va(boot,h.loads(boot),a,end-a);_,norm=h.at_va(client,h.loads(client),a,end-a);assert raw==norm
        stem=save('BOOT',a,end,raw,norm,[]);(out/(stem+'.c')).write_text(decomp[a])
    driver=read('extracted/MODULES2/SNDDRV.IRX');assert sha(driver)=='5e0c4b405af26c8dff2a249515037ac87d80bbaad38a88431b74ceea47ddf330'
    d=ROOT/'native_prototype/frontend_iteration5/audio_source/decompiled';b=bodies(d/'decompiled.c')
    ins={int(r['address'],16):bytes.fromhex(r['bytes'])for r in csv.DictReader((d/'instructions.tsv').open(),delimiter='\t')}
    for a,end in[(0x4e0,0x530),(0x17a4,0x1c5c),(0x1c5c,0x1f70)]:
        raw=driver[0xa0+a:0xa0+end];n=0
        for pc in range(a,end,4):
            if pc in ins:assert ins[pc]==raw[pc-a:pc-a+4];n+=1
        stem=save('SNDDRV',a,end,raw,raw,[],n);(out/(stem+'.c')).write_text(b[a])
    rodata=driver[0x9240:0x96b0];(out/'snddrv_rodata_000091a0.bin').write_bytes(rodata)
    proof=dict(inputs=inputs,functions=rows,rodata_sha256=sha(rodata),words=sum((r['end']-r['address'])//4 for r in rows),
        relocations=sum(len(r['relocations'])for r in rows),original_instruction_comparisons=sum(r['checked_instructions']for r in rows),mismatches=0,
        limits=['Explicit complete address extents include padding; Ghidra discontiguous body byte counts are not treated as contiguous extents.',
                'External kernel/driver calls remain test boundaries; no original hardware or native execution claimed.'])
    (out/'evidence.json').write_text(json.dumps(proof,indent=2)+'\n');print(json.dumps({k:proof[k]for k in('words','relocations','original_instruction_comparisons','mismatches')}))
if __name__=='__main__':main()
