from pathlib import Path
import hashlib,json,re
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[2];OUT=HERE/'raster_review';OUT.mkdir(exist_ok=True)
text=(ROOT/'decompiled/client_engine/decompiled.c').read_text(encoding='utf-8')
functions={int(c[0],16):c for line in (ROOT/'decompiled/client_engine/functions.tsv').read_text().splitlines() if (c:=line.split('\t')) and re.fullmatch('[0-9a-fA-F]{8}',c[0])}
raw=(ROOT/'module_research/recovered_AUT/SUPPORT.REL').read_bytes();records=[]
for address in (0x818560,0x818de8,0x82a210,0x82a3b0,0x82a458,0x82a798,0x82a948,0x82af80,0x82b280,0x82c198,0x82c1f8):
    fn=functions[address];start=text.index('/* ===== %08x '%address);end=text.find('/* ===== ',start+12)
    source=text[start:end if end>=0 else None];off=address-0x800000;size=int(fn[2]);body=raw[off:off+size]
    stem=f'{address:08x}';(OUT/(stem+'.c')).write_text(source);(OUT/(stem+'.mips.bin')).write_bytes(body)
    records.append({'address':address,'rel_offset':off,'name':fn[1],'size':size,'sha256':hashlib.sha256(body).hexdigest()})
(OUT/'source.json').write_text(json.dumps({'support_sha256':hashlib.sha256(raw).hexdigest(),'functions':records},indent=2)+'\n')
print('Extracted',len(records),'bounded source functions.')
