"""Pin original SUPPORT progress/geometry/material code and UI atlas records."""
from pathlib import Path
import hashlib,json,re,struct,sys
HERE=Path(__file__).resolve().parent;PROJECT=HERE.parents[1];ROOT=PROJECT.parents[1]
def sha(b):return hashlib.sha256(b).hexdigest()
def main():
    rp=ROOT/'module_research/recovered_AUT/SUPPORT.REL';raw=rp.read_bytes()
    ep=ROOT/'game_modules/CLIENT.analysis.elf';elf=ep.read_bytes()
    dp=ROOT/'decompiled/client_engine/decompiled.c';text=dp.read_text()
    priorp=ROOT/'native_prototype/front_end_fidelity/support_work/support_ui_evidence.json'
    prior=json.loads(priorp.read_text())
    assert sha(elf)==prior['inputs']['elf']['sha256']
    assert sha(dp.read_bytes())==prior['inputs']['pseudocode']['sha256']
    assert sha(raw)=='8940ab3962f6a6ab643d061b3504e28fc656451fa03c4d639a0e9681a0900cb5'
    patchp=ROOT/'game_modules/CLIENT.analysis.patches.json'
    patches={p['source_offset']:p for p in json.loads(patchp.read_text()) if p['module']=='SUPPORT'}
    shoff=struct.unpack_from('<I',elf,32)[0];ss,sn=struct.unpack_from('<HH',elf,46)
    sections=[struct.unpack_from('<10I',elf,shoff+i*ss)for i in range(sn)]
    def va(a,n):
        for s in sections:
            if s[1]!=8 and s[3]<=a and a+n<=s[3]+s[5]:return elf[s[4]+a-s[3]:s[4]+a-s[3]+n]
        raise ValueError(hex(a))
    sizesp=ROOT/'decompiled/client_engine/functions.tsv'
    sizes={int(c[0],16):int(c[2])for l in sizesp.read_text().splitlines()[1:]if len(c:=l.split('\t'))>2}
    addresses=[0x8c66a0,0x8c4d90,0x8c0f98,0x8c1858,0x8c2848,0x8c30e8,0x8c3598,0x8c3768,
               0x8c4b48,0x8c4b78,0x8c4c00,0x8c6da8,0x8c6e40,0x8c79f0,
               0x8186f8,0x8202b8,0x824f50,0x819680,0x81f178,0x81f4f0]
    rows=[]
    for a in addresses:
        size=sizes[a];off=a-0x800000;old=raw[off:off+size];norm=va(a,size);ps=[]
        for i in range(0,size,4):
            word=struct.unpack_from('<I',old,i)[0];p=patches.get(off+i)
            if p:assert p['old_word']==word;ps.append(p)
            assert struct.unpack_from('<I',norm,i)[0]==(p['new_word']if p else word)
        start=text.index(f'/* ===== {a:08x} ');end=text.find('/* ===== ',start+12);body=text[start:end if end>=0 else None]
        (HERE/f'{a:08x}.original_mips.bin').write_bytes(old);(HERE/f'{a:08x}.analysis_mips.bin').write_bytes(norm)
        (HERE/f'{a:08x}.c').write_bytes(body.encode())
        rows.append(dict(address=hex(a),rel_offset=off,bytes=size,original_sha256=sha(old),analysis_sha256=sha(norm),pseudocode_sha256=sha(body.encode()),relocations=ps))
    atlas=[]
    for id in [0x3d,0x65,0x66,0x67,0x68,0x69,0x6a]:
        off=0x109df8+id*36;b=raw[off:off+36];assert b==va(0x800000+off,36)
        ints=struct.unpack('<7IfI',b)
        atlas.append(dict(id=id,rel_offset=off,sha256=sha(b),record=list(ints)))
    report=dict(inputs={str(p.relative_to(ROOT)):sha(p.read_bytes())for p in [rp,ep,dp,patchp,priorp,sizesp]},
        functions=rows,ui_records=atlas,words_verified=sum(r['bytes']//4 for r in rows),mismatches=0,
        scope='Relocation-checked source words; static analysis and host instruction interpretation only, not PS2 execution.')
    (HERE/'source_evidence.json').write_text(json.dumps(report,indent=2)+'\n')
    try:
        sys.path.insert(0,str(ROOT/'native_prototype/front_end_fidelity/asset_work/runtime'))
        from capstone import Cs,CS_ARCH_MIPS,CS_MODE_MIPS32,CS_MODE_LITTLE_ENDIAN
        cs=Cs(CS_ARCH_MIPS,CS_MODE_MIPS32|CS_MODE_LITTLE_ENDIAN)
        listing=[]
        binary=(HERE/'008c66a0.analysis_mips.bin').read_bytes()
        for i in range(0,len(binary),4):
            b=binary[i:i+4];w=struct.unpack('<I',b)[0]
            if w>>26 in(0x1e,0x1f):
                listing.append(f'{0x8c66a0+i:08x} {b.hex()} R5900 '+('lq'if w>>26==0x1e else 'sq')+f' r{(w>>16)&31}, {w&65535}(r{(w>>21)&31})')
            else:
                dis=list(cs.disasm(b,0x8c66a0+i))
                listing.append(f'{0x8c66a0+i:08x} {b.hex()} '+(' ; '.join(x.mnemonic+' '+x.op_str for x in dis)if dis else 'UNDECODED'))
        (HERE/'progress_capstone.txt').write_text('\n'.join(listing)+'\n')
    except ImportError:pass
    print(json.dumps(dict(functions=len(rows),words=report['words_verified'],records=atlas)))
if __name__=='__main__':main()
