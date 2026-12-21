"""Trace BOOT's SNDDRV choice and SUPPORT BGM arena reservation on the linked disc."""
import argparse
from collections import Counter
import json
import sys
import struct
from pathlib import Path
from hashlib import sha256

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
sys.path.insert(0,str(ROOT/'tools'))
from tools.frame_ee import FrameEE,STACK
from tools.registry_audit import linked_images,constant
from tools.map_systems import Evidence,hx,OUT,check
from audio_driver import BUILDS,SoundDriver
import audio_oracle as audio
import re

BOOT = 0x100000
DEVICE = 0x20000
VERSION = 0x8ff560
QUEUE,REPLY,USED,RPC = 0x90f640,0x90f840,0x90fa40,0x90fc48
SYSCALLS = (0x13e848,0x142e68,0x140078,0x11b2e0,0x11b7b8,0x11bbb0,0x131ee8,
            0x102380,0x102950,0x13c0d0,0x13c070,0x1135d0,0x114130,0x113ff8,
            0x118030,0x101ed8,0x101b30,0x131470,0x13f278)
BODY = ((0x424638,0x424748),(0x8b7288,0x8b72b4),(0x8b7378,0x8b7380),(0x1002dc,0x100320),(0x100e40,0x1012cc),(0x101380,0x101570),
        (0x805b18,0x805d18),(0x8b66e0,0x8b6a64),(0x8b7560,0x8b7584),
        (0x8b8390,0x8b8410),(0x8b8840,0x8b8c90),(0x8b9318,0x8b9538))


def scan(images):
    targets = (0x101380,0x101478,0x8b68b8,0x8b7560)
    sites = {t:[] for t in targets}
    for b,raw in images.items():
        for i,(word,) in enumerate(struct.iter_unpack('<I',raw[:len(raw)//4*4])):
            if word>>26 in (2,3):
                pc = (word&0x3ffffff)<<2
                if pc in sites:
                    sites[pc].append(hx(b+4*i))
    check(sites[0x8b68b8]==[hx(0x100318)],'other version writer')
    return {hx(t):v for t,v in sites.items()}


def probe(images,e,rejections=0,fail_bind=False):
    m = FrameEE(e)
    m.mem[BOOT:BOOT+len(images[BOOT])] = images[BOOT]
    m.code.append(range(BOOT,BOOT+len(images[BOOT])))
    m.words = {pc:m.read(pc) for a,b in BODY for pc in range(a,b,4)}
    m.hooks.update({pc:constant(0) for pc in SYSCALLS})
    m.hooks.update({0x1442b8:constant(1),0x144280:constant(1)})
    writes = []
    original = m.store
    def store(p,v,n=4):
        if p==VERSION and n==4 or QUEUE<=p<=RPC+0x80-n:
            if p==VERSION:
                writes.append(v)
            m.mem[p:p+n] = (v&((1<<(8*n))-1)).to_bytes(n,'little')
        else:
            original(p,v,n)
    m.store = store
    def string(p):
        return bytes(m.mem[p:m.mem.index(0,p,p+128)])
    def fmt(r):
        dst,pattern,name = r[4:7]
        path = string(pattern)%string(name)
        check(len(path)<128 and dst==r[29],'IRX formatter')
        store(dst,int.from_bytes(path,'little'),1+len(path))
        r[2] = len(path)

    loads = []
    attempts = Counter()
    def load(r):
        path = string(r[4]).decode('ascii')
        folder,name = path.split('\\')[1:]
        check(path.startswith('cdrom0:\\') and name.endswith(';1') and
              (ROOT/'extracted'/folder/name[:-2]).is_file(),'IRX exists '+path)
        attempts[name]+=1
        reject = name in ('CDSTREAM.IRX;1','SNDDRV.IRX;1') and attempts[name]<=rejections
        r[2] = -0x10001 if reject else 100+len(loads)
        loads.append(dict(path=path,site=hx(r[31]-8),argument_bytes=r[5],result=r[2]))

    m.hooks.update({0x132be0:fmt,0x143db8:load})
    sp = STACK-0x400
    m.run(0x1002dc,registers={19:0x30000,29:sp},stop=0x100320,final_sp=sp)
    check(writes==[1] and m.run(0x8b68c8)==1,'set version')
    selected = []
    for i,name in enumerate(('CDSTREAM.IRX','SNDDRV.IRX')):
        paths = [row for row in loads if row['path'].endswith('\\'+name+';1')]
        check(len(paths)==rejections+1 and all('\\MODULES2\\' in r['path'] for r in paths)
              and paths[-1]['result']==m.read(0x1609d0+4*i),'driver selection')
        selected.append(paths[-1]['path'])
    driver = next(b for b in BUILDS if b.folder==selected[-1].split('\\')[1])
    check(driver.ring_size==m.run(0x8b7560),'geometry')
    heap = iter((0x40000,0x42000))
    def alloc(r):
        check(r[4]==0xc00,'128 nodes')
        r[2] = next(heap)

    def bind(r):
        check(r[4:7]==[RPC,0x2112,0],'RPC service')
        if not fail_bind:
            store(RPC+0x24,1)
        r[2] = -1 if fail_bind else 0

    sent = []
    def post(r):
        check(r[4:12]==[RPC,0x80f0,0,QUEUE,512,REPLY,512,0],'RPC packet')
        sent.append([m.read(QUEUE+i) for i in (0,4,8)])
        for i,v in enumerate((0,0,0x100000,0x20000)):
            store(REPLY+i*4,v)
        r[2] = 0
    requests = []
    m.hooks.update({0x8e0ad8:alloc,0x13eeb8:bind,0x13f088:post})
    m.watch[0x8b8958] = lambda r:requests.append(r[5])
    check(m.run(0x8b66e0,DEVICE)==DEVICE,'device construction')
    result = m.run(0x8b68d8,DEVICE)
    base = m.read(DEVICE+0x1178)
    free = m.read(DEVICE+0xcf0)
    cursor,remaining = m.read(free+16),m.read(free+20)
    if fail_bind:
        check(result==0xffffffff and not requests and not sent and not base,'bind failure')
    else:
        check(result==0 and requests==[2*driver.ring_size] and sent==[[1,0,0]],'init')
        check(base==0x5040 and cursor==base+requests[0] and cursor+remaining==0x1ff000,
              'SPU arena')
    delivery = {} if fail_bind else request(m,driver,base)
    return dict(delivery=delivery,reject_each=rejections,bind_failed=fail_bind,loads=loads,version_writes=writes,
                selected=selected,commands=sent,requests=requests,base=hx(base),
                cursor=hx(cursor),remaining=hx(remaining),result=hx(result),steps=m.steps)


def request(m,driver,base):
    """Input literal taken from linked CLIENT. Producer of that input is supplied."""
    owner = DEVICE-0x4fe0
    def string(p):
        return bytes(m.mem[p:m.mem.index(0,p,p+32)])
    def copy(r):
        dst,src = r[4:6]
        data = string(src)
        check(dst in (owner+0xc190,DEVICE+0xd6c),'slot')
        m.store(dst,int.from_bytes(data,'little'),len(data)+1)
        r[2] = dst
    m.hooks[0x133304] = copy
    m.hooks[0x1338a8] = lambda r:r.__setitem__(2,len(string(r[4])))
    name = string(0x52f498)
    check(name==b'bgm\\qeynos.bgm','linked path')
    m.run(0x424638,owner,0x52f498)
    m.store(owner+0xc188,0x3f800000)
    m.run(0x424690,owner)
    check(not string(DEVICE+0xd6c),'positive delay')
    m.store(owner+0xc188,0)
    m.run(0x424690,owner)
    check(string(DEVICE+0xd6c)==name and m.read(owner+0xc18c)==1,'slot zero')
    ee = audio.AudioOracle()
    ee.ram[audio.DEVICE:audio.DEVICE+0x117c] = m.mem[DEVICE:DEVICE+0x117c]
    ee.run(audio.TAIL)
    packet = next(evt[2] for evt in ee.events if evt[:2]==('post',0))
    iop = SoundDriver(driver)
    reply = iop.send(packet)
    check(('open',name) in iop.events and reply[6]==1,'IOP open')
    rings = [iop.word(driver.fd+i) for i in (-8,-4)]
    check(rings==[base,base+driver.ring_size],'SPU ring addresses')
    return dict(conditional_input=name.decode('ascii'),rings=list(map(hx,rings)),
                command=struct.unpack_from('<I',packet,4)[0],driver_sha256=driver.sha256,
                packet_sha256=sha256(packet).hexdigest(),tail_steps=ee.steps,iop_steps=iop.steps)


def filenames():
    root = ROOT/'extracted'
    voices = sorted(p.relative_to(root).as_posix() for p in (root/'BGM').glob('VO*/*.BGM'))
    targets = {Path(s).name.lower() for s in voices}
    seen = Counter()
    prefixes = Counter()
    scans = 0
    size = 0
    for path in sorted(root.rglob('*')):
        if not path.is_file() or path.suffix in ('.BGM','.PSS'):
            continue
        scans += 1
        with path.open('rb') as f:
            carry = b''
            while data:=f.read(16<<20):
                size += len(data)
                block = carry+data.lower()
                for stride,term in ((1,b'.bgm'),(2,b'.\0b\0g\0m\0')):
                    pos = block.find(term)
                    while pos!=-1:
                        if pos+len(term)>len(carry):
                            start = pos
                            while start>=stride and (block[start-stride:start][:1] in
                                    b'abcdefghijklmnopqrstuvwxyz0123456789_-' and
                                    (stride==1 or block[start-1]==0)):
                                start -= stride
                            if start<pos:
                                name = block[start:pos:stride].decode('ascii')+'.bgm'
                                seen[name]+=1
                        pos = block.find(term,pos+1)
                for match in re.finditer(rb'vo[12][/\\]|v\0o\0[12]\0[/\\]\0',block):
                    if match.end()>len(carry):
                        prefixes[path.relative_to(root).as_posix()]+=1
                carry = block[-256:]
    return dict(files=scans,bytes=size,voices=voices,basename_counts=dict(sorted(seen.items())),
                voice_name_matches=sorted(set(seen)&targets),raw_prefix_counts=dict(prefixes))


def verify(write=False):
    e = Evidence()
    images = linked_images()
    report = dict(scope='Controlled linked BOOT and SUPPORT. Synthetic IOP services, bind, '
                  'reply and request producer. Filename scan covers extracted bytes except BGM and PSS.',
                  direct_sites=scan(images),trials=[probe(images,e),probe(images,e,2),
                  probe(images,e,fail_bind=True)],filenames=filenames())
    path = OUT/'vo_audit.json'
    raw = (json.dumps(report,indent=2)+'\n').encode()
    if write and not path.exists():
        with path.open('xb') as f:
            f.write(raw)
    check(path.read_bytes()==raw,'VO audit changed')
    return report


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true',help='create absent report')
    report = verify(parser.parse_args().write)
    print(report['trials'][0]['selected'],report['trials'][0]['delivery']['rings'])
    names = report['filenames']
    print(names['files'],'files,',len(names['voices']),'VO tracks, matches',names['voice_name_matches'])
