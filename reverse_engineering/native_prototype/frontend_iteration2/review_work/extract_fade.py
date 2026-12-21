from pathlib import Path
import hashlib,json,re,struct
HERE=Path(__file__).resolve().parent/'fade_source';HERE.mkdir(exist_ok=True)
ROOT=HERE.parents[3]
text=(ROOT/'decompiled/client_engine/decompiled.c').read_text()
table={int(c[0],16):c for line in (ROOT/'decompiled/client_engine/functions.tsv').read_text().splitlines() if(c:=line.split('\t')) and re.fullmatch('[0-9a-fA-F]{8}',c[0])}
raw=(ROOT/'module_research/recovered_AUT/SUPPORT.REL').read_bytes();records=[]
for address in (0x818470,0x818560,0x8186f8,0x8190b8,0x819680):
    fn=table[address];start=text.index('/* ===== %08x '%address);end=text.find('/* ===== ',start+12)
    body=raw[address-0x800000:address-0x800000+int(fn[2])]
    (HERE/f'{address:08x}.c').write_text(text[start:end if end>=0 else None])
    (HERE/f'{address:08x}.mips.bin').write_bytes(body)
    records.append({'address':address,'rel_offset':address-0x800000,'name':fn[1],'size':len(body),'sha256':hashlib.sha256(body).hexdigest()})
(HERE/'source.json').write_text(json.dumps({'support_sha256':hashlib.sha256(raw).hexdigest(),'functions':records},indent=2)+'\n')
vu=(ROOT/'vu_research/raster_vu_microcode.bin').read_bytes()
mapping=json.loads((ROOT/'vu_research/upload_map.json').read_text())
for block in mapping['upload']['blocks']:
    assert vu[int(block['vu_byte_start'],16):int(block['vu_byte_end_exclusive'],16)]==raw[int(block['source_start'],16):int(block['source_end_exclusive'],16)]
critical={0x433:(0x400001bf,0x000002ff),0x5f3:(0x1007280d,0x000002ff),
          0x5f4:(0x81fa3b7c,0x000002ff),0x5f5:(0x01f55802,0x000002ff),
          0x5f9:(0x8000033c,0x01faad6a),0x5fd:(0x8000033c,0x01f7a97c),
          0x601:(0x81e9bb7d,0x000002ff)}
for address,pair in critical.items():assert struct.unpack_from('<II',vu,address*8)==pair
lines=(ROOT/'vu_research/raster_disassembly.txt').read_text().splitlines()
selected=[]
for line in lines:
    m=re.match(r'^([0-9A-F]{3}) \|',line)
    if m and (0x40d<=int(m[1],16)<=0x436 or 0x5f3<=int(m[1],16)<=0x608):selected.append(line)
(HERE/'solid_vu_pairs.txt').write_text('\n'.join(selected)+'\n')
(HERE/'vu_proof.json').write_text(json.dumps({'all_upload_blocks_match_support':True,'vu_sha256':hashlib.sha256(vu).hexdigest(),'critical_lower_upper_words':{hex(k):[hex(w) for w in v] for k,v in critical.items()},'execution':False},indent=2)+'\n')
