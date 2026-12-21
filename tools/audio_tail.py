"""MODULES2 worker and EE retry from original words, with scripted I/O and actual disc lengths."""
import csv
from collections import Counter
from contextlib import closing
import re
import sqlite3
import struct

from audit_link import ROOT, OUT, check, segments
from audio_driver import SoundDriver, BUILDS
from audio_oracle import AudioOracle, DEVICE, RESPONSE, PATH, PLAY, STOP, TAIL, bits

CHUNK, SPU, SECTOR = 0x20000, 0x140000, 700
STATE, HALF, CURSOR = 0x11220, 0x11224, 0x11230


class Worker(SoundDriver):
    """Capture each submit, with scripted next address changes and immediate completion."""

    def __init__(self):
        super().__init__(BUILDS[1])
        self.code.update({pc:self.word(pc) for pc in range(0x614,0xbb0,4)})

    def external(self,pc,r):
        if pc==self.b.blank:
            self.tick += 1
            if self.tick>32 or self.word(STATE)==6:
                self.put(self.gp-0x7fec,1)  # exit at worker loop head
            return 0
        if pc==0x8ee8:
            half = self.word(HALF)
            if self.hold:
                self.hold -= 1
            else:
                half = 1-half
            self.events.append(('position',half))
            return SPU+half*0x10000
        if pc==0x8ee0:
            return 0  # voice address programming
        if pc==0xc90:
            self.events.append(('submit',r[4]))
            return 0
        if pc==0x8f4c:
            check(r[7]==1,'read mode')
            self.events.append(('request',*r[4:7]))
            return 0
        return super().external(pc,r)

    def play(self,packet,size,hold=0):
        self.hold = hold
        self.put(0x9610,SECTOR)
        self.put(0x9614,size)
        self.put(CURSOR,SECTOR)
        check(self.send(packet)[6]==1 and self.word(STATE)==3,'prime command')
        # Bound each run of the inherited interpreter. Preserve all driver globals.
        for _ in range(8):
            self.tick = 0
            self.put(self.gp-0x7fec,0)
            self.run(0x614)
            if self.word(STATE)==6:
                break
        check(self.word(STATE)==6 and self.word(self.b.fd)==0xffffffff,'unclosed stream')
        return self.events


def frame(ee):
    ee.events.clear()
    ee.run(TAIL)
    return [e[2] for e in ee.events if e[0]=='post']


def simulate(path,size,*,hold=0,stop=False):
    """Force the path into slot 0. This is a probe, independent of retail selection."""
    name = path.replace('/','\\').encode('ascii')
    check(len(name)<32 and 0<=size<=128*CHUNK and 0<=hold<=32,'fixture bounds')
    ee = AudioOracle()
    ee.put(DEVICE+0x1178,SPU)
    ee.put(DEVICE+0x1174,bits(1))
    ee.put(DEVICE+0xd64,bits(1))
    ee.ram[PATH:PATH+len(name)+1] = name+b'\0'
    ee.run(PLAY,DEVICE,0,PATH)
    start,poll = frame(ee)
    check(struct.unpack_from('<6I',poll)==(2,15,1,16383,3,0),'unexpected poll')
    driver = Worker()
    events = driver.play(start,size,hold)
    full,tail = divmod(size,CHUNK)
    requests = full+int(bool(tail))
    check(('open',name) in events,'path mismatch')
    check([e for e in events if e[0]=='request']==[
        ('request',SECTOR+i*64,64,0x200000+(i%2)*CHUNK) for i in range(requests)
    ] and driver.word(CURSOR)==SECTOR+64*requests,'read progression')
    check([e[1] for e in events if e[0]=='submit']==
          [i%2 for i in range(full) if full>=2],'unexpected transfer')
    controls = [e for e in events if e[0] in ('core','switch','close')]
    check(controls==([('switch',0x1501,0xc00000),('core',5,0),
                      ('switch',0x1601,0xc00000)] if full>=2 else [])+[('close',0)],'switches')
    branch = {0:0x760,1:0x7b8}.get(full,0xaf0)
    check(driver.visited & {0x760,0x7b8,0xaf0}=={branch},'wrong failure branch')
    check(driver.send(poll)[6]==0,'inactive status after close')
    ee.put(RESPONSE+24,driver.word(driver.b.status+24))
    if stop:
        ee.run(STOP,DEVICE,0)
    retry = [p for p in frame(ee) if struct.unpack_from('<I',p,4)[0]==13]
    check([p[:48] for p in retry]==([] if stop else [start[:48]]),'EE reissue')
    # Inspect the raw count separately at the final chunk boundary with fresh FD.
    probe = SoundDriver(BUILDS[1])
    stage = probe.read_tail(size,full*CHUNK)
    probe.put(CURSOR,1000+64*full)
    raw = probe.run(0x1134,0,0x200000,CHUNK)
    check(stage==-1 and raw==(tail-CHUNK+2048 if tail else 0),'raw count or threshold')
    return dict(path=path,bytes=size,full=full,tail=tail,raw=raw,stage=stage,
                read_requests=requests,submits=sum(e[0]=='submit' for e in events),
                positions=sum(e[0]=='position' for e in events),exit_store=f'{branch:04x}',
                key_on=int(len(controls)>1),ee_retry=len(retry),iop_steps=driver.steps)


def inventory():
    with closing(sqlite3.connect((ROOT/'assets/frontiers.sqlite').as_uri()+'?mode=ro',uri=True)) as db:
        literal = Counter(p for p, in db.execute('select disc_path from literal'))
        stream = Counter(p for p, in db.execute('select disc_path from stream'))
    for file in sorted((ROOT/'extracted').rglob('*.BGM')):
        name = file.relative_to(ROOT/'extracted').as_posix()
        yield dict(simulate(name,file.stat().st_size),literal=literal[name],stream=stream[name],
                   battle_pattern=int(bool(re.fullmatch(r'BGM/BATTLE\d\d\.BGM',name))))


if __name__=='__main__':
    rows = list(inventory())
    with (OUT/'audio_tail_detail.tsv').open('w',encoding='utf8',newline='') as f:
        report = csv.DictWriter(f,fieldnames=list(rows[0]),delimiter='\t',lineterminator='\n')
        report.writeheader()
        report.writerows(rows)
    data = segments((OUT/'Frontiers.elf').read_bytes())
    print('ASCII VO1/VO2 directory fragments',sum(len(re.findall(rb'(?i)vo[12][\\/]',s)) for s in data.values()))
    print(len(rows),'paths',sum(r['iop_steps'] for r in rows),'IOP steps')
    print(Counter((r['tail'],r['exit_store']) for r in rows))
    print('Literal, stream, format matches',*(sum(r[k] for r in rows) for k in ('literal','stream','battle_pattern')))
