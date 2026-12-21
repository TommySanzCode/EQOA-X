from pathlib import Path
import hashlib,json,struct
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[2]
inv=json.loads((ROOT/'iso_inventory.json').read_text(encoding='utf-8-sig'))
entry=next(e for e in inv['entries'] if e['path']=='/DATA/UISOUND.TXT');assert entry['size']<8192
with Path(inv['source']).open('rb') as f:f.seek(entry['offset']);data=f.read(entry['size'])
text=data.decode('utf-16');lines=text.splitlines()
support=(ROOT/'module_research/recovered_AUT/SUPPORT.REL').read_bytes()
sounds=[]
for ident in (8,9,11,13,15):
    name=lines[ident-1].split('\t')[0];h=0
    for c in name.encode('ascii'):h=(h*131+c)&0xffffffff
    sounds.append({'sound_id':ident,'table_line':ident,'name':name,'resource_hex':f'{h:08x}',
                   'gain_bits':f'{struct.unpack_from("<I",support,0x109d48+ident*8+4)[0]:08x}',
                   'gain':struct.unpack_from('<f',support,0x109d48+ident*8+4)[0]})
report={'source':entry,'sha256':hashlib.sha256(data).hexdigest(),'lines':lines,'selected_sounds':sounds,
        'basis':'VIUI::SoundPlay0x8c42f0 calls GetString(id,0); GetString0x8c0408 is 1-based. GetUISound uses gain at SUPPORT+0x109d48+8*id+4.'}
(HERE/'ui_sounds.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
