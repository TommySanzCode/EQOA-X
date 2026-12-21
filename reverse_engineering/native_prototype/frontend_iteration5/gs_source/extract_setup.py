from pathlib import Path
import hashlib,json,re
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[2]
old=ROOT/'native_prototype/front_end_fidelity/source_work/decompiled_callbacks'
text=(old/'decompiled.c').read_text()
table={int(c[0],16):c for line in (old/'functions.tsv').read_text().splitlines() if(c:=line.split('\t')) and re.fullmatch('[0-9a-fA-F]{8}',c[0])}
raw=(ROOT/'module_research/recovered_AUT/SETUP.REL').read_bytes();records=[]
for address in (0x4048a0,0x4053c0,0x4148b8):
    fn=table[address];start=text.index('/* ===== %08x '%address);end=text.find('/* ===== ',start+12)
    body=raw[address-0x400000:address-0x400000+int(fn[2])]
    (HERE/f'{address:08x}.c').write_text(text[start:end if end>=0 else None])
    (HERE/f'{address:08x}.mips.bin').write_bytes(body)
    records.append({'address':address,'rel_offset':address-0x400000,'name':fn[1],'size':len(body),'sha256':hashlib.sha256(body).hexdigest()})
(HERE/'setup_source.json').write_text(json.dumps({'setup_sha256':hashlib.sha256(raw).hexdigest(),'functions':records},indent=2)+'\n')
print('Preserved three original SETUP functions.')
