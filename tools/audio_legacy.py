"""Exercise MODULES/SNDDRV worker instructions at disc file lengths, without I/O."""
import argparse
import json
import struct

from audit_link import ROOT, OUT, check
from audio_driver import SoundDriver, BUILDS
from audio_oracle import AudioOracle, DEVICE, PATH, PLAY, bits
from audio_tail import frame, SPU, SECTOR

STATE, HALF, CURSOR, MODE = 0x110fc, 0x11100, 0x1110c, 0x11110
CHUNK = 0x8000
REPORT = OUT/'audio_legacy.json'


def module_version(build):
    data = (ROOT/'extracted'/build.folder/'SNDDRV.IRX').read_bytes()
    ph = struct.unpack_from('<I',data,28)[0]
    metadata = struct.unpack_from('<I',data,ph+4)[0]
    return hex(struct.unpack_from('<H',data,metadata+24)[0])


class LegacyWorker(SoundDriver):
    """Simulate immediate transfer readiness and script voice address crossings."""

    def __init__(self):
        super().__init__(BUILDS[0])
        self.ram.extend(bytes(0x228000-len(self.ram)))
        for lo,hi in ((0x5ac,0xbe0),(0xc24,0xf14),(0x1090,0x1340)):
            self.code.update({pc:self.word(pc) for pc in range(lo,hi,4)})
        for pc,ordinal in ((0x8e90,6),(0x8ea0,11)):
            check((self.word(pc),self.word(pc+4))==(0x03e00008,0x24000000|ordinal),'CD stub')
        self.put(MODE,0xffffffff)  # require all four real SB instructions
        self.hold = self.reject = self.tick = 0
        self.events = []

    def external(self,pc,r):
        if pc==self.b.blank:
            self.tick += 1
            if self.tick>32 or self.word(STATE)==6:
                self.put(self.gp-0x7fec,1)
        elif pc==0x8e44:
            half = self.word(HALF)
            if self.hold:
                self.hold -= 1
            else:
                half = 1-half
            self.events.append(('position',half))
            return SPU+half*0x4000
        elif pc==0x8e3c:
            self.events.append(('address',r[4],r[5]))
        elif pc==0x8c88:
            return 0
        elif pc==0x8e5c and r[31]==0xdfc:
            check(r[4:6]==[1,0],'transfer poll')
            return 1
        elif pc==0x8e54:
            index = self.word(0x11104)
            lane = self.word(0x11138)-1
            source = 0x200000+index*0x20000+lane*0x4000
            dest = SPU+index*0x4000+lane*CHUNK
            check(index in (0,1) and lane in (0,1) and r[4:8]==[1,0,source,dest]
                  and self.word(r[29]+16)==0x4000,'transfer arguments')
            expected = ((1,6),(17,2)) if index==0 else ((0x3ff1,3),)
            check(all(self.ram[source+i]==v for i,v in expected),'ADPCM flags')
            self.events.append(('submit' if lane==0 else 'second',index))
            return 0x4000
        elif pc==0x8e90:
            check(r[7]==MODE and self.word(MODE)==0,'read mode')
            if self.reject:
                self.reject -= 1
                self.events.append(('reject',*r[4:7]))
                return 0
            self.events.append(('request',*r[4:7]))
            check(r[6] in (0x200000,0x220000),'stage')
            self.ram[r[6]:r[6]+CHUNK] = bytes(CHUNK)
            return 1
        elif pc==0x8ea0:
            check(r[4]==0,'sync mode')
            self.events.append(('sync',))
        else:
            return super().external(pc,r)
        return 0

    def setup(self,size):
        self.put(0x94ec,SECTOR)
        self.put(0x94f0,size)
        self.put(CURSOR,SECTOR)

    def play(self,packet,size,hold=0,reject=0):
        check(0<=size<=512*CHUNK and 0<=hold<=32 and 0<=reject<=4,'fixture bounds')
        self.hold,self.reject = hold,reject
        self.setup(size)
        check(self.send(packet)[6]==1 and self.word(STATE)==3,'prime command')
        for _ in range(36):
            self.tick = 0
            self.put(self.gp-0x7fec,0)
            self.run(0x5ac)
            if self.word(STATE)==6:
                break
        check(self.word(STATE)==6 and self.word(self.b.fd)==0xffffffff,'unclosed stream')
        return self.events


def simulate(path,size,*,hold=0,reject=0):
    name = path.replace('/','\\').encode('ascii')
    check(len(name)<32 and b'\0' not in name,'path length')
    ee = AudioOracle()
    ee.put(DEVICE+0x1178,SPU)
    ee.put(DEVICE+0x1174,bits(1))
    ee.put(DEVICE+0xd64,bits(1))
    ee.ram[PATH:PATH+len(name)+1] = name+b'\0'
    ee.run(PLAY,DEVICE,0,PATH)
    start,poll = frame(ee)
    worker = LegacyWorker()
    events = worker.play(start,size,hold,reject)
    count,tail = divmod(size,CHUNK)
    reads = count+int(bool(tail))
    check(('open',name) in events,'open path')
    requests = [('request',SECTOR+i*16,16,0x200000+(i%2)*0x20000) for i in range(reads)]
    check([e for e in events if e[0]=='request']==requests and
          events.count(('sync',))==reads and worker.word(CURSOR)==SECTOR+reads*16,'sector progression')
    submits = [e[1] for e in events if e[0]=='submit']
    check(submits==[i%2 for i in range(count) if count>=2],'alternating submissions')
    check([e[1] for e in events if e[0]=='second']==submits,'second transfers')
    controls = [e for e in events if e[0] in ('address','switch','core','close')]
    check(controls==([('address',0x206d,SPU),('address',0x206f,SPU+CHUNK),
                     ('switch',0x1501,0xc00000),('core',5,0),
                     ('switch',0x1601,0xc00000)] if count>=2 else [])+[('close',0)],'controls')
    branch = {0:0x6f8,1:0x750}.get(count,0xa88)
    check(worker.visited & {0x6f8,0x750,0xa88}=={branch},'failure branch')
    check(worker.send(poll)[6]==0,'status after close')
    return dict(path=path,bytes=size,requests=reads,submits=len(submits),transfers=2*len(submits),
                positions=sum(e[0]=='position' for e in events),
                rejections=sum(e[0]=='reject' for e in events),
                exit_store=hex(branch),iop_steps=worker.steps)


def inventory():
    disc = ROOT/'extracted'
    rows = [simulate(file.relative_to(disc).as_posix(),file.stat().st_size)
            for file in sorted(disc.rglob('*.BGM'))]
    check(len(rows)==107 and all(r['bytes']==CHUNK*r['submits'] for r in rows),'disc coverage')
    return dict(driver=BUILDS[0].folder,sha256=BUILDS[0].sha256,
                module_versions={b.folder:module_version(b) for b in BUILDS},
                scope='Injected names, synthetic CD and voice events. Retail route unknown.',
                files=len(rows),submits=sum(r['submits'] for r in rows),
                iop_steps=sum(r['iop_steps'] for r in rows),rows=rows)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true')
    args = parser.parse_args()
    result = inventory()
    report = (json.dumps(result,indent=2)+'\n').encode('utf8')
    if args.write:
        REPORT.write_bytes(report)
    check(REPORT.read_bytes()==report,'legacy audio report mismatch')
    print({k:v for k,v in result.items() if k!='rows'})
