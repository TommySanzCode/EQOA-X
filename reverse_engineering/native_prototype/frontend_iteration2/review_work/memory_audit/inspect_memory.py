from pathlib import Path
import hashlib,json,struct
HERE=Path(__file__).resolve().parent;M=HERE.parents[1];ROOT=M.parents[1];SDK=ROOT/'vendor/nxdk'
records=[]
for p in HERE.glob('*.su'):
    for line in p.read_text().splitlines():
        name,size,kind=line.rsplit('\t',2)
        records.append({'unit':p.stem,'name':name,'bytes':int(size),'kind':kind})
records.sort(key=lambda x:x['bytes'],reverse=True)
(HERE/'stack_frames.json').write_text(json.dumps(records,indent=2)+'\n')
print('Largest 20 frames:',json.dumps(records[:20],indent=2))
for rel in ['lib/pbkit/pbkit.c','lib/pbkit/pbkit_pushbuffer.c','lib/pbkit/pbkit_pushbuffer.h']:
    p=SDK/rel
    for n,line in enumerate(p.read_text().splitlines(),1):
        if any(s in line for s in ['pb_Size','pb_GpuInstMem','MmClaimGpu']):print(f'{rel}:{n}:{line}')
images={}
pe=M/'xbox/main.exe';xbe=M/'xbox/bin/default.xbe'
if pe.is_file():
    b=pe.read_bytes();p=struct.unpack_from('<I',b,0x3c)[0];o=p+24
    assert b[p:p+4]==b'PE\0\0' and struct.unpack_from('<H',b,o)[0]==0x10b
    n,opts=struct.unpack_from('<H',b,p+6)[0],struct.unpack_from('<H',b,p+20)[0]
    sections=[]
    for i in range(n):
        off=o+opts+40*i;name=b[off:off+8].rstrip(b'\0').decode();vsize,rva,rawsize,rawoff=struct.unpack_from('<4I',b,off+8)
        sections.append({'name':name,'virtual_size':vsize,'rva':rva,'raw_size':rawsize})
    images['pe']={'path':str(pe.relative_to(M)),'sha256':hashlib.sha256(b).hexdigest(),'image_size':struct.unpack_from('<I',b,o+56)[0],'stack_reserve':struct.unpack_from('<I',b,o+72)[0],'stack_commit':struct.unpack_from('<I',b,o+76)[0],'heap_reserve':struct.unpack_from('<I',b,o+80)[0],'heap_commit':struct.unpack_from('<I',b,o+84)[0],'sections':sections}
if xbe.is_file():
    b=xbe.read_bytes();assert b[:4]==b'XBEH'
    images['xbe']={'path':str(xbe.relative_to(M)),'sha256':hashlib.sha256(b).hexdigest(),'image_size':struct.unpack_from('<I',b,0x10c)[0],'stack_bytes_at_0x130':struct.unpack_from('<I',b,0x130)[0]}
(HERE/'image_snapshot.json').write_text(json.dumps(images,indent=2)+'\n')
print('Images:',json.dumps(images,indent=2))
