from pathlib import Path
import hashlib,json,re
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[2]
text=(ROOT/'decompiled/client_engine/decompiled.c').read_text()
table={int(c[0],16):c for line in (ROOT/'decompiled/client_engine/functions.tsv').read_text().splitlines() if(c:=line.split('\t')) and re.fullmatch('[0-9a-fA-F]{8}',c[0])}
raw=(ROOT/'module_research/recovered_AUT/SUPPORT.REL').read_bytes();records=[]
for address in (0x8c7b18,0x8c7c38,0x8c7c70,0x8c7cc0,0x8c5770,0x8c5ee8,0x8c6f30,0x8c4b78,0x8c4c00,0x8c4cd0,0x8c6c68,0x8c6d10,0x8c6da8,0x8c7ec0,0x8c7f20,0x8c84f8,0x820a28):
    fn=table[address];start=text.index('/* ===== %08x '%address);end=text.find('/* ===== ',start+12)
    body=raw[address-0x800000:address-0x800000+int(fn[2])]
    (HERE/f'{address:08x}.c').write_text(text[start:end if end>=0 else None])
    (HERE/f'{address:08x}.mips.bin').write_bytes(body)
    records.append({'address':address,'rel_offset':address-0x800000,'name':fn[1],'size':len(body),'sha256':hashlib.sha256(body).hexdigest()})
(HERE/'source.json').write_text(json.dumps({'support_sha256':hashlib.sha256(raw).hexdigest(),'functions':records},indent=2)+'\n')
