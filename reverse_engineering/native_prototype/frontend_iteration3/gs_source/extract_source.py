from pathlib import Path
import hashlib,json,re,struct
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
text=(ROOT/'decompiled/client_engine/decompiled.c').read_text(encoding='utf-8')
functions={int(c[0],16):c for line in (ROOT/'decompiled/client_engine/functions.tsv').read_text().splitlines() if (c:=line.split('\t')) and re.fullmatch('[0-9a-fA-F]{8}',c[0])}
raw=(ROOT/'module_research/recovered_AUT/SUPPORT.REL').read_bytes();records=[]
addresses=(0x818560,0x818960,0x818de8,0x819238,0x81b918,0x81c420,0x81cbb0,0x81d2c8,0x81ffa0,0x820a28,0x820c48,0x8240f8,0x8241a8,0x8243f0,0x824460,0x824740,0x824cb0,0x825378,0x82af80,0x82b280,0x82c1f8,0x830c48,0x8312c0,0x831990,0x81f178,0x81f2a0,0x81f3c0,0x81f4f0,0x81e8e8,0x81e968,0x116dd0,0x117118)
elf=(ROOT/'game_modules/CLIENT.analysis.elf').read_bytes()
shoff=struct.unpack_from('<I',elf,32)[0];shentsize,shnum=struct.unpack_from('<HH',elf,46)
sections=[struct.unpack_from('<10I',elf,shoff+i*shentsize) for i in range(shnum)]
boot=(ROOT/'extracted/SLUS_207.44').read_bytes()
phoff=struct.unpack_from('<I',boot,28)[0];phsize,phnum=struct.unpack_from('<HH',boot,42)
segments=[struct.unpack_from('<8I',boot,phoff+i*phsize) for i in range(phnum)]
addresses+= (0x81c4e8,0x1170b8,0x8c12c0,0x8c1378,0x8c3bc8,0x81f078,0x81c6d0,0x117300,0x117408,0x825450,0x824320,0x8190b8)
addresses+=(0x8c1410,0x8c1500)
for address in addresses:
    fn=functions[address];start=text.index('/* ===== %08x '%address);end=text.find('/* ===== ',start+12)
    source=text[start:end if end>=0 else None];off=address-0x800000;size=int(fn[2]);body=raw[off:off+size]
    origin='SUPPORT.REL'
    if address<0x800000:
        sec=next(s for s in sections if s[3]<=address and address+size<=s[3]+s[5] and s[1]!=8)
        analysis_body=elf[sec[4]+address-sec[3]:sec[4]+address-sec[3]+size]
        seg=next(s for s in segments if s[0]==1 and s[2]<=address and address+size<=s[2]+s[4])
        off=seg[1]+address-seg[2];body=boot[off:off+size];origin='extracted/SLUS_207.44'
        assert body==analysis_body
    stem=f'{address:08x}';(HERE/(stem+'.c')).write_text(source);(HERE/(stem+'.mips.bin')).write_bytes(body)
    records.append({'address':address,'source':origin,'source_offset':off,'name':fn[1],'size':size,'sha256':hashlib.sha256(body).hexdigest()})
(HERE/'source.json').write_text(json.dumps({'support_sha256':hashlib.sha256(raw).hexdigest(),'boot_sha256':hashlib.sha256(boot).hexdigest(),'functions':records},indent=2)+'\n')
print('Extracted',len(records),'bounded source functions.')
