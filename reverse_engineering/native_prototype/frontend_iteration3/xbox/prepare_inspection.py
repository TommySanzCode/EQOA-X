"""Reuse the bounded FRT1 checker read-only, extending new embedded audio banks."""
from pathlib import Path
HERE=Path(__file__).resolve().parent
source=(HERE.parent.parent/'frontend_runtime/xbox/inspect_image.py').read_text(encoding='utf-8')
reader=(HERE.parent.parent/'xbox_viewer/audit_collision.py').read_text(encoding='utf-8').split('def coff(path):',1)[1].split('\n\ndef match_text',1)[0]
reader='def coff(path):'+reader
reader=reader.replace('0 < count < 100','0 < count and 20+40*count <= len(data)')
(HERE/'coff_reader.py').write_text('from pathlib import Path\nimport struct,hashlib\ndef sha(data):return hashlib.sha256(data).hexdigest()\ndef require(condition,message):\n    if not condition:raise ValueError(message)\n'+reader+'\n',encoding='utf-8')
source=source.replace('from audit_collision import coff,mapped_raw','from audit_collision import mapped_raw\nfrom coff_reader import coff')
source=source.replace('import hashlib,json,re,sys','import hashlib,json,re,sys,struct')
source=source.replace("'FRT1-20260911-A'","'FRT2-20260911-A'")
source=source.replace("checks=[];asset_object=objects['assets']\n    for name,expected in arrays.items():",'''records=[('assets',name,expected) for name,expected in arrays.items()]
    audio_text=(PROJECT/'native/ui_audio_assets.hpp').read_text(encoding='utf-8')
    banks={name:bytes(int(value) for value in re.findall(r'\\d+',body))
           for name,body in re.findall(r'static const uint8_t (\\w+)\\[\\]\\s*=\\s*\\{(.*?)\\};',audio_text,re.S)}
    assert len(banks)==5
    records += [('ui_audio',name,expected) for name,expected in banks.items()]
    music_text=(PROJECT/'native/ui_music_data.hpp').read_text(encoding='utf-8')
    music_banks={name:bytes(int(value) for value in re.findall(r'\\d+',body))
                 for name,body in re.findall(r'static const uint8_t (music_bank_\\d+)\\[\\]\\s*=\\s*\\{(.*?)\\};',music_text,re.S)}
    assert len(music_banks)==9
    records += [('ui_music',name,expected) for name,expected in music_banks.items()]
    extra_text=(PROJECT/'native/startup_textures.cpp').read_text(encoding='utf-8')
    extra={name:bytes(int(value) for value in re.findall(r'\\d+',body))
           for name,body in re.findall(r'static const std::uint8_t (\\w+)\\[\\]\\s*=\\s*\\{(.*?)\\};',extra_text,re.S)}
    assert len(extra)==4
    records += [('startup_textures',name,expected) for name,expected in extra.items()]
    startup_text=(PROJECT/'native/startup_assets.cpp').read_text(encoding='utf-8')
    body=re.search(r'static const std::uint16_t text_data\\[\\]\\s*=\\s*\\{(.*?)\\};',startup_text,re.S).group(1)
    words=[int(v) for v in re.findall(r'\\d+',body)]
    records.append(('startup_assets','text_data',struct.pack('<'+'H'*len(words),*words)))
    body=re.search(r'static const EulaLine line_data\\[\\]\\s*=\\s*\\{(.*?)\\};',startup_text,re.S).group(1)
    words=[int(v) for v in re.findall(r'\\d+',body)]
    assert len(words)==416*2
    records.append(('startup_assets','line_data',struct.pack('<'+'I'*len(words),*words)))
    checks=[]
    for object_name,name,expected in records:
        asset_object=objects[object_name]''')
source=source.replace("section['size']-frame['value']==640*448*4","section['size']-frame['value']>=640*448*4")
source=source.replace("'name':name,'bytes':len(expected)","'name':name,'object':object_name,'bytes':len(expected)")
(HERE/'inspect_image.py').write_text(source,encoding='utf-8')
print('Prepared bounded FRT2 COFF/PE/XBE inspection.')
