from pathlib import Path
import hashlib,json,re
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[2];OUT=HERE.parent/'geometry_source';OUT.mkdir(exist_ok=True)
text=(ROOT/'decompiled/client_engine/decompiled.c').read_text(encoding='utf-8')
functions={int(c[0],16):c for line in (ROOT/'decompiled/client_engine/functions.tsv').read_text().splitlines() if (c:=line.split('\t')) and re.fullmatch('[0-9a-fA-F]{8}',c[0])}
raw=(ROOT/'module_research/recovered_AUT/SUPPORT.REL').read_bytes();records=[]
for address in (0x8c1858,0x8c1958,0x8c1e08,0x8c24d8,0x8c2848,0x8c30e8,0x8c3598,0x8c3768):
    fn=functions[address];start=text.index('/* ===== %08x '%address);end=text.find('/* ===== ',start+12)
    source=text[start:end if end>=0 else None];off=address-0x800000;size=int(fn[2]);body=raw[off:off+size]
    stem=f'{address:08x}';(OUT/(stem+'.c')).write_text(source);(OUT/(stem+'.mips.bin')).write_bytes(body)
    records.append({'address':address,'rel_offset':off,'name':fn[1],'size':size,'sha256':hashlib.sha256(body).hexdigest()})
(OUT/'source.json').write_text(json.dumps({'support_sha256':hashlib.sha256(raw).hexdigest(),'functions':records},indent=2)+'\n')
print('Extracted',len(records),'geometry source functions.')
