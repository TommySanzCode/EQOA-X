"""Small, private read-only xemu test discs backed by an intact all-region ISO.

Only the root directory entry for default.xbe changes. The test executable
starts at a cluster boundary after the base image. This is a qcow2 v2 guest
image for the emulator, never a physical Xbox distribution format.
https://www.qemu.org/docs/master/interop/qcow2.html
https://github.com/xemu-project/xemu/blob/master/system/vl.c
"""
import hashlib
import json
from pathlib import Path
import re
import struct

from verify_release import check,digest

LAB=Path(__file__).resolve().parent/'runs/boot-focus'
CLUSTER=65536
ENTRIES=CLUSTER//8
COPIED=1<<63
HEADER=struct.Struct('>4sIQIIQIIQQIIQ')
BACKING='all157'
# Only these two exact relative paths are allowed outside the fixture directory.
# The cold-boot helper verifies the paths, content and profile directory.
BOOT_BASE='../../../dist/playtests/Build-06f/EQOA-Frontiers-06f.iso'
HDD_BASE='../../../../../reverse_engineering/native_prototype/xemu_media/candidates/frt8_b/initial_hdd.qcow2'


def entry(stream,limit,member=b'default.xbe'):
    check(member in (b'default.xbe',b'client.xbe'),'Unexpected image entry')
    stream.seek(32*2048)
    magic,lba,length=struct.unpack('<20sII',stream.read(28))
    check(magic==b'MICROSOFT*XBOX*MEDIA' and 14<=length<=4096 and
          lba>32 and lba*2048+length<=limit,'Unexpected test root')
    stream.seek(lba*2048)
    table=stream.read(length)
    stack=[0]
    seen=set()
    matched=[]
    while stack:
        p=stack.pop()
        check(p not in seen and 0<=p<=length-14,'Invalid directory')
        seen.add(p)
        left,right,start,size,attr,n=struct.unpack_from('<HHIIBB',table,p)
        check(n and p+14+n<=length and start*2048+size<=limit,'Invalid member')
        if table[p+14:p+14+n].lower()==member and not attr&16:
            matched.append(lba*2048+p+4)
        stack.extend(v*4 for v in (left,right) if v)
    check(len(matched)==1,'Expected one executable')
    return matched[0]


def blocks(limit,patch,data,read_at):
    check(0<limit<4*1024**3 and limit%2048==0 and
          0<len(data)<=32*1024**2 and data[:4]==b'XBEH','Unsupported test input')
    start=(limit+CLUSTER-1)//CLUSTER
    changed={}
    sector=struct.pack('<II',start*(CLUSTER//2048),len(data))
    for pos,value in enumerate(sector,patch):
        index,offset=divmod(pos,CLUSTER)
        if index not in changed:
            check((index+1)*CLUSTER<=limit,'Directory must be within the base')
            chunk=read_at(index*CLUSTER,CLUSTER)
            check(len(chunk)==CLUSTER,'Short directory read')
            changed[index]=bytearray(chunk)
        changed[index][offset]=value
    for i,k in enumerate(range(0,len(data),CLUSTER)):
        changed[start+i]=data[k:k+CLUSTER].ljust(CLUSTER,b'\0')
    return start*CLUSTER,(max(changed)+1)*CLUSTER,changed


def encode(backing,size,chunks):
    """One refcount table, one 16-bit refcount block and ordinary L2 tables."""
    check(re.fullmatch(r'[a-z0-9]+\.iso',backing) or backing in (BOOT_BASE,HDD_BASE),'Local base filename required')
    if backing==HDD_BASE:check(not chunks and size==8*1024**3,'Empty 8 GiB disk layer required')
    name=backing.encode('ascii')
    parts=[bytearray(CLUSTER) for _ in range(4)]
    header,refs,counts,l1=parts
    capacity=ENTRIES*CLUSTER
    n=(size+capacity-1)//capacity
    check(1<=n<=ENTRIES,'Image too large')
    HEADER.pack_into(header,0,b'QFI\xfb',2,96,len(name),16,size,0,n,
                     3*CLUSTER,CLUSTER,1,0,0)
    fmt=b'qcow2' if backing==HDD_BASE else b'raw'
    struct.pack_into('>II',header,72,0xe2792aca,len(fmt))
    header[80:80+len(fmt)]=fmt
    header[96:96+len(name)]=name
    struct.pack_into('>Q',refs,0,CLUSTER*2)
    tables={}
    for index,chunk in sorted(chunks.items()):
        check(0<=index<size//CLUSTER and len(chunk)==CLUSTER,'Bad patch range')
        outer,inner=divmod(index,ENTRIES)
        if outer not in tables:
            struct.pack_into('>Q',l1,8*outer,COPIED|len(parts)*CLUSTER)
            tables[outer]=bytearray(CLUSTER)
            parts.append(tables[outer])
        struct.pack_into('>Q',tables[outer],8*inner,COPIED|len(parts)*CLUSTER)
        parts.append(chunk)
    check(len(parts)<=CLUSTER//2,'One refcount block exceeded')
    counts[:2*len(parts)]=b'\x00\x01'*len(parts)
    return b''.join(parts)



def build_data(base,exe,expected,header):
    """Construct only the changed blocks. Never open the backing files for writing."""
    check(base.parent==exe.parent.parent and base.resolve()==base and exe.resolve()==exe,
          'Base and private binary must stay in the lab')
    check(base.name==BACKING+'.iso' and exe.name=='default.xbe' and
          re.fullmatch('[a-z]+[0-9]+[a-z]*',exe.parent.name),'Invalid private test names')
    check(base.is_file() and 0<exe.stat().st_size<=32*1024*1024,'Missing test data')
    check(digest(base)==header['disc'] and header['start']=='survey' and
          header['media']['files']==expected,'Backing image or media changed')
    return overlay(base,exe,header['disc'])


def overlay(base,exe,base_hash,*,launcher=False):
    """Package verified immutable inputs without modifying the launcher's source."""
    limit=base.stat().st_size
    data=exe.read_bytes()
    with base.open('rb') as f:
        patch=entry(f,limit,b'client.xbe' if launcher else b'default.xbe')
        def read_at(offset,size):
            f.seek(offset)
            return f.read(size)
        at,size,chunks=blocks(limit,patch,data,read_at)
    if launcher:check(base==(LAB/BOOT_BASE).resolve(strict=True),'Unexpected boot base')
    backing=BOOT_BASE if launcher else base.name
    image=encode(backing,size,chunks)
    rec=dict(type='qcow2',backing=backing,base_sha256=base_hash,
             xbe_offset=at,root_record=patch,bytes=len(image),virtual=size,
             xbe=hashlib.sha256(data).hexdigest(),disc=hashlib.sha256(image).hexdigest())
    return image,rec


def produce(folder,media,create=False):
    check(folder.parent==LAB and folder.resolve()==folder and LAB.resolve()==LAB,
          'Expected a private offline replay folder')
    out=folder.with_suffix('.qcow2')
    check(out.resolve()==out and not out.is_symlink(),'Indirect diagnostic output')
    base=LAB/(BACKING+'.iso')
    header=json.loads((LAB/BACKING/'build.json').read_bytes())
    raw,record=build_data(base,folder/'default.xbe',media['files'],header)
    if create:
        with out.open('xb') as f:f.write(raw)
    check(digest(out)==record['disc'],'Changed overlay')
    return record


def verify(tag):
    check(re.fullmatch('[a-z]+[0-9]+[a-z]*',tag),'Private test name required')
    folder=LAB/tag
    meta=json.loads((folder/'build.json').read_bytes())
    rec=produce(folder,meta['media'])
    check(rec==meta['layer'] and meta['xbe']==rec['xbe'] and meta['disc']==rec['disc'],
          'Wrong image definition')
    return rec


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('name')
    print(verify(p.parse_args().name))
