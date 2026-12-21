"""Bounded IRX command delivery for the two disc SNDDRV builds.

The jump table, BGM handlers and response builder run against the original
file-backed words at link base zero. Services are synthetic test boundaries.
"""
from dataclasses import dataclass
import hashlib
import struct

from audit_link import ROOT, OUT, check, segments
from playback_oracle import sx

PACKET,STACK,RETURN = 0x90000,0xa0000,0xb0000
MASK = 0xffffffff


@dataclass(frozen=True)
class Driver:
    folder: str
    sha256: str
    rpc: int
    table: int
    status: int
    fd: int
    start: int
    stop: int
    volume: int
    libsd5: int
    poll: int
    blank: int
    clear: int
    log: int
    open: int
    close: int
    ring_size: int

    @property
    def dispatch(self):
        return self.rpc - 0x4b8


BUILDS = (
    Driver('MODULES','ad2f85183ee6fc6234c419e62bb1ae2a53e36d0f6ee337ad17db06cced93ebfe',
           0x1bc0,0x919c,0x1001c,0x11134,0x25c,0x3a0,0x4c8,
           0x8e24,0xdbc,0x8df8,0x8d14,0x8ce8,0xf14,0x148c,0x8000),
    Driver('MODULES2','5e0c4b405af26c8dff2a249515037ac87d80bbaad38a88431b74ceea47ddf330',
           0x1c5c,0x92c0,0x10140,0x11258,0x2a0,0x408,0x530,
           0x8ec8,0xe34,0x8e9c,0x8db0,0x8d84,0xf8c,0x1528,0x20000),
)


class SoundDriver:
    def __init__(self,build):
        self.b = b = build
        irx = (ROOT/'extracted'/b.folder/'SNDDRV.IRX').read_bytes()
        check(hashlib.sha256(irx).hexdigest()==b.sha256, 'unexpected sound driver revision')
        ph = struct.unpack_from('<I',irx,28)[0]
        kind,info = struct.unpack_from('<II',irx,ph)
        check(kind==0x70000080 and irx[info+26:info+39]==b'visounddriver', 'IOP metadata')
        self.gp = struct.unpack_from('<I',irx,info+8)[0]
        self.ram = bytearray(STACK+64)
        load = segments(irx)[0]
        self.ram[:len(load)] = load
        self.code = {pc:self.word(pc) for start,end in
                     ((b.start,b.volume+0xe4),(b.dispatch,b.rpc+0x314)) for pc in range(start,end,4)}
        if b.folder=='MODULES2':
            for lo,hi in ((0xbb0,0xc4c),(0x1134,0x13dc)):
                self.code.update({pc:self.word(pc) for pc in range(lo,hi,4)})
        for i,ordinal in enumerate((5,6,7,9,10,11,17,19)):
            a = b.libsd5 + 8*i
            check(self.word(a)==0x03e00008 and self.word(a+4)==0x24000000|ordinal,'libsd stub')
        for i,pc in ((13,b.start),(14,b.stop),(15,b.volume)):
            block = self.word(b.table+4*i)
            inst = self.code[block+{13:20,14:0,15:12}[i]]
            check(inst==(0xc000000 | pc>>2),'BGM jump target')
        check(self.word(b.table+12)==b.rpc-0x6c,'command 3 expected default path')
        self.steps = 0
        self.visited = set()
        # Synthetic initial state. No driver or kernel init is assumed.
        self.put(b.fd,-1)
        self.put(b.fd-16,0x200000)
        self.put(b.fd-12,0x220000)

    def word(self,addr):
        return struct.unpack_from('<I',self.ram,addr)[0]

    def put(self,addr,v):
        struct.pack_into('<I',self.ram,addr,v&MASK)

    def external(self,pc,r):
        b = self.b
        x,y,n = r[4:7]
        if pc==b.open:
            check(PACKET<=x<=PACKET+480,'open path pointer')
            self.events.append(('open',bytes(self.ram[x:self.ram.index(0,x,x+32)])))
            return self.descriptor
        if pc==b.close:
            self.events.append(('close',x))
        elif pc==b.poll:
            if self.waits:
                self.waits -= 1
                return 0
            return 1
        elif pc==b.blank:
            # One scripted worker acknowledgment on the first blank of a stop.
            self.events.append(('blank',))
            self.put(b.fd-44,0)
        elif pc==b.clear:
            check((x,y,n) in ((0x200000,0,b.ring_size),(0x220000,0,b.ring_size)), 'staging clear')
            self.events.append(('clear',x,n))
        elif pc==b.libsd5:
            self.events.append(('volume',x,y))
        elif pc==b.libsd5+8:
            check(0x500<=x<0x530,'unexpected voice parameter')
            return self.masks[x&1] >> ((x-0x500)//2) & 1
        elif b.folder=='MODULES2' and pc==0x8f4c:
            check(y==64 and n==0x200000 and r[7]==1,'unexpected disc request')
            self.events.append(('request',x,y))
        elif b.folder=='MODULES2' and pc in (0x8f54,0x8f5c):
            return 0  # scripted successful completion, no sector data read
        elif pc==b.libsd5+16:
            self.events.append(('switch',x,y))
        elif pc==b.libsd5+40:
            self.events.append(('core',x,y))
        elif pc not in (b.log,b.libsd5+56):
            raise ValueError(f'unknown IRX service {pc:#x}')
        return 0

    def send(self,packet,*,descriptor=0,waits=0,masks=(0,0)):
        check(len(packet)==512,'expected one RPC buffer')
        self.ram[PACKET:PACKET+512] = packet
        self.events = []
        self.descriptor,self.waits,self.masks = descriptor,waits,masks
        result = self.run(self.b.rpc,0x80f0,PACKET,512)
        check(result==self.b.status,'IOP response pointer')
        return struct.unpack_from('<24I',self.ram,result)

    def read_tail(self,length,offset):
        """Simulate the MODULES2 staging helper at a sector-aligned offset."""
        check(self.b.folder=='MODULES2' and offset%2048==0, 'unsupported driver or offset')
        self.events = []
        self.put(self.b.fd,0)
        self.put(0x9610,1000)  # synthetic first sector
        self.put(0x9614,length)
        self.put(0x11230,1000+offset//2048)
        return self.run(0xbb0,0)

    def run(self,entry,*args):
        r = [0]*32
        r[4:4+len(args)] = args
        r[28],r[29],r[31] = self.gp,STACK,RETURN
        b = self.b
        pc,after = entry,entry+4
        pending = None
        for _ in range(22000):
            if pc==RETURN:
                check(r[29]==STACK, 'IOP return frame')
                return sx(r[2])
            if pc not in self.code:
                check(pending is None,'unexpected pending external load')
                r[2] = self.external(pc,r)&MASK
                pc,after = r[31],r[31]+4
                continue
            self.steps += 1
            self.visited.add(pc)
            w = self.code[pc]
            at,pc,after = pc,after,after+4
            op,s,t,d = w>>26,w>>21&31,w>>16&31,w>>11&31
            sh,fn,imm = w>>6&31,w&63,sx(w,16)
            x,y = r[s],r[t]
            # R3000 load delay. Operands see the prior contents for one slot.
            if pending:
                reg,val = pending
                r[reg] = val
                pending = None
            address = (x+imm)&MASK
            if op==0 and fn==0:
                r[d] = (y<<sh)&MASK
            elif op==0 and fn==2:
                r[d] = y>>sh
            elif op==0 and fn==3:
                r[d] = (sx(y)>>sh)&MASK
            elif op==0 and fn==4:
                r[d] = (y<<(x&31))&MASK
            elif op==0 and fn==8:
                after = x
            elif op==0 and fn==33:
                r[d] = (x+y)&MASK
            elif op==0 and fn==35:
                r[d] = (x-y)&MASK
            elif op==0 and fn==37:
                r[d] = x|y
            elif op==0 and fn==39:
                r[d] = ~(x|y)&MASK
            elif op==0 and fn==42:
                r[d] = int(sx(x)<sx(y))
            elif op==0 and fn==43:
                r[d] = int(x<y)
            elif op in (2,3):
                if op==3:
                    r[31] = at+8
                after = (w&0x3ffffff)<<2
            elif op in (4,5) or (op==1 and t in (0,1)):
                if ((x==y)==(op==4) if op!=1 else (sx(x)<0)==(t==0)):
                    after = at+4+imm*4
            elif op==9:
                r[t] = address
            elif op==10:
                r[t] = int(sx(x)<imm)
            elif op==11:
                r[t] = int(x<(imm&MASK))
            elif op==12:
                r[t] = x&(imm&65535)
            elif op==13:
                r[t] = x|(imm&65535)
            elif op==14:
                r[t] = x^(imm&65535)
            elif op==15:
                r[t] = (imm&65535)<<16
            elif op==40 and b==BUILDS[0] and at in (0xc74,0xc8c,0xca4,0xcbc,0xcdc,0xcf4):
                check(s==2 and t==3 and imm==0 and
                      (0x200000<=address<0x208000 or 0x220000<=address<0x228000)
                      and address<len(self.ram),'IRX staging flag store')
                self.ram[address] = y&255
            elif op==40 and b==BUILDS[0]:
                # MODULES read setup only. Four sb zero instructions clear the mode.
                check(at in (0x1128,0x1130,0x1138,0x1140) and s==1 and t==0 and
                      address==0x11110+(at-0x1128)//8,'IRX mode byte store')
                self.ram[address] = 0
            elif op in (35,37,43):
                size = 2 if op==37 else 4
                check(address%size==0 and (STACK-256<=address<STACK+12 or
                      PACKET<=address<PACKET+512 or b.table<=address<b.fd+12),'IRX address')
                if op==43:
                    check((STACK-256<=address<STACK+12 or b.status<=address<b.status+96 or
                           b.fd-56<=address<b.fd+12),'IRX store')
                    self.put(address,y)
                else:
                    pending = (t,self.word(address) & (65535 if op==37 else MASK))
            else:
                raise ValueError(f'unknown IOP word {w:#x} at {at:#x}')
            r[0] = 0
        raise ValueError('IOP traversal bound exceeded')


def report():
    """One line per explicit dispatch target, plus command 3 (default branch)."""
    lines = ['build\trpc\tdispatch\ttable\tcommand\tblock\thandler\tbgm_ring_bytes']
    for build in BUILDS:
        drv = SoundDriver(build)
        table = [drv.word(build.table+4*i) for i in range(100)]
        for i,block in enumerate(table):
            dest = ''
            if block==table[3]:
                if i!=3:
                    continue
            else:
                end = min(pc for pc in table if pc>block)
                calls = [w for pc in range(block,end,4) if (w:=drv.code[pc])>>26==3]
                check(len(calls)==1,'unexpected dispatch call')
                dest = f'{(calls[0]&0x3ffffff)*4:08x}'
            lines.append(f'{build.folder}\t{build.rpc:08x}\t{build.dispatch:08x}\t{build.table:08x}'
                         f'\t{i}\t{block:08x}\t{dest}\t{build.ring_size}')
    return '\n'.join(lines)+'\n'


def tails():
    """Probe file-size metadata only, never read adjacent sectors."""
    drv = SoundDriver(BUILDS[1])
    lines = ['path\tbytes\tfull_chunks\tfinal_fragment\trequest_sectors\tstage_result']
    for file in sorted((ROOT/'extracted/BGM').rglob('*.BGM')):
        size = file.stat().st_size
        count,tail = divmod(size,0x20000)
        offset = count*0x20000
        check(drv.read_tail(size,offset)==-1, 'unexpected final staging result')
        check(drv.events==([('request',1000+offset//2048,64)] if tail else []), 'tail request')
        if count:
            check(drv.read_tail(size,offset-0x20000)==0, 'full chunk failed')
        name = file.relative_to(ROOT/'extracted').as_posix()
        lines.append(f'{name}\t{size}\t{count}\t{tail}\t{64 if tail else 0}\t-1')
    return '\n'.join(lines)+'\n'


if __name__=='__main__':
    text = report()
    (OUT/'audio_drivers.tsv').write_text(text,encoding='utf8')
    (OUT/'audio_tail_checks.tsv').write_text(tails(),encoding='utf8')
    print('Indexed',text.count('\n')-1,'command rows across both SNDDRV modules')
