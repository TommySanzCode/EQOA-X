"""Pin selected existing original-source recovery and local decoder inventory."""
import hashlib,json,re,struct
from pathlib import Path
HERE=Path(__file__).resolve().parent
NATIVE=HERE.parent.parent
ROOT=NATIVE.parent
OLD=NATIVE/'front_end_fidelity'
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
    return h.hexdigest()
sources={
    OLD/'source_work/decompiled_callbacks/decompiled.c':('00401000','004015d0','00401658','0040e800','0040e870','0040e9e0','0040ea48','0040bc68','00409480'),
    OLD/'media_work/support_movie_pipeline.c':('008dcd48','008dcf80','008dd038','008dd198','008ddb40','008ddca0','008ddd60'),
    OLD/'media_work/support_media_focus.c':('008dbc88','008dbd48','008dbdd0','008dbe60','008dbf58','008dc070','008dc088')}
records=[]
for path,addresses in sources.items():
    parts=re.split(r'(?=/\* ===== [0-9a-f]{8} )',path.read_text(encoding='utf-8'))
    for address in addresses:
        chosen=[s for s in parts if s.startswith('/* ===== '+address+' ')];assert len(chosen)==1,address
        p=HERE/f'{address}.analysis.c';p.write_text(chosen[0],encoding='utf-8')
        records.append({'address':address,'file':p.name,'sha256':sha(p),'source':str(path),'source_sha256':sha(path)})
elf=OLD/'source_work/SETUP.analysis.elf';b=elf.read_bytes();assert b[:5]==b'\x7fELF\x01'
phoff=struct.unpack_from('<I',b,28)[0];entry,count=struct.unpack_from('<HH',b,42)
segments=[struct.unpack_from('<8I',b,phoff+i*entry) for i in range(count)]
def raw(address,size):
    found=[s for s in segments if s[0]==1 and s[2]<=address and address+size<=s[2]+s[4]];assert len(found)==1
    s=found[0];return b[s[1]+address-s[2]:s[1]+address-s[2]+size]
strings={f'0x{a:08x}':raw(a,100).split(b'\0',1)[0].decode('ascii') for a in (0x483340,0x483350,0x4833a0,0x483018)}
roots=[ROOT/'vendor/nxdk',Path('C:/msys64/mingw64/include'),Path('C:/ffmpeg')]
found=[]
for root in roots:
    for p in root.rglob('*'):
        if p.is_file() and any(s in p.name.lower() for s in ('mpeg','libavcodec','xvid','theora')):
            found.append({'path':str(p),'bytes':p.stat().st_size,'sha256':sha(p)})
archives=[{'path':str(p),'bytes':p.stat().st_size,'sha256':sha(p)} for p in (ROOT/'vendor/nxdk/lib').glob('*.lib')]
ffmpeg=Path('C:/ffmpeg/bin/ffmpeg.exe')
with ffmpeg.open('rb') as f:
    head=f.read(64);f.seek(struct.unpack_from('<I',head,60)[0]);pe=f.read(6)
assert pe[:4]==b'PE\0\0'
report={'pseudocode_excerpts':records,'analysis_elf_sha256':sha(elf),'original_literals':strings,
        'searched_roots':[str(p) for p in roots],'decoder_named_files':found,'existing_nxdk_archives':archives,
        'ffmpeg_machine_hex':hex(struct.unpack_from('<H',pe,4)[0]),
        'limits':'Scoped local filenames/archive inventory, not a claim that every installed executable was searched. Pseudocode is analysis output; function machine-word validation is not added here.',
        'original_execution':False,'target_execution':False}
(HERE/'movie_source_inventory.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
print(json.dumps({'excerpts':len(records),'original_literals':strings,'decoder_named_files':len(found),'ffmpeg_machine':report['ffmpeg_machine_hex']}))
