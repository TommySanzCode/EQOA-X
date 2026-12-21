"""Bounded mastery list model and EE trace with private fixture heap."""
import struct
from tools.world_index import CLIENT, MASTERY, machine
from tools.map_systems import check
from tools.frame_ee import signed

LIST, DETAIL = MASTERY+0x400, MASTERY+0xac
STREAM, DATA, WINDOW, PRIMARY, SECONDARY = 0x80000, 0x81000, 0x90000, 0x91000, 0x92000
ROUTINES = (0x444a40,0x444b00,0x444b68,0x444c10,0x444d98,
            0x444748,0x444810,0x4448d8,0x444fb0,0x445010,0x445088,
            0x4450d8,0x445138,0x4451b0,0x445200,0x445260,0x4452d8,
            0x4805c8,0x457f88,0x443598)


def growth(keys, fail_at=None):
    """Reconstruct the append-only case. fail_at is a synthetic null new result."""
    cap = 0
    sizes, retained = [], []
    free = False
    for key in keys:
        if not free:
            cap = 2*cap if cap else 1
            sizes.append(160*cap)
            if len(sizes) == fail_at:
                continue
        retained.append(key)
        free = len(retained)<cap
    return sizes,cap,retained


def detail_target(active, focused, second, index, has_key):
    if not active and not focused:
        return -1,None
    if index == -1:
        return 0,None
    return 0,SECONDARY if second and not has_key else PRIMARY


class ThrowPath(Exception):
    """Normal execution halted on entry to exception storage allocation."""


class MasteryTrace:
    def __init__(self,e):
        m = self.m = machine(e)
        m.words.update({pc:e.read(pc) for a in ROUTINES for pc in e.body(a)})
        m.words.update({pc:e.read(pc) for pc in range(0x419870,0x419890,4)})
        m.words.update({pc:e.read(pc) for pc in range(0x515d68,0x515f80,4)})
        self.new_null = None
        self.malloc_null = None
        self.misalignment = 0
        self.events, self.sizes, self.releases = [], [], []
        self.live = {}
        self.next = 0xa0000

        def copy(r):
            dst,src,n = r[4:7]
            check(DATA <= src <= src+n <= DATA+0x8000,'bounded source')
            if n:
                m.store(dst,m.read(src,n),n)
            r[2] = dst

        def alloc(r):
            size = r[4]
            self.sizes.append(size)
            if len(self.sizes) in (self.new_null,self.malloc_null):
                r[2] = 0
                return
            addr = self.next + self.misalignment
            self.next += (size+31)&~15
            check(0<size<=0x10000 and self.next<0x300000,'fixture heap')
            self.live[addr] = size
            m.mem[addr:addr+size] = b'\xaa'*size
            r[2] = addr

        def release(r):
            self.releases.append(self.live.pop(r[4]))

        def throwing(r):
            check(r[4]==4,'exception size')
            raise ThrowPath()

        m.hooks = {0x1309bc:copy,0x130b70:lambda r:m.store(r[4],0,r[6]),
                   0x1008d8:alloc,0x1009d0:release,0x5176a0:throwing,
                   0x481778:lambda r:self.events.append(('bind',r[4],r[5])),
                   0x484510:lambda r:self.events.append(('bind',r[4],r[5])),
                   0x422c98:lambda r:self.events.append(('focus',r[4],r[5]))}
        self.alloc = alloc
        m.store(CLIENT,0x526b40)
        m.store(MASTERY,CLIENT)
        m.store(MASTERY+4,WINDOW)
        m.store(WINDOW+0x18,CLIENT)
        m.store(WINDOW+0x23c,PRIMARY)
        m.store(WINDOW+0x240,SECONDARY)
        check(m.read(0x523fb0)==0,'initial new handler')

    def inject_retry(self,ordinal):
        self.malloc_null=ordinal
        handler=0x94000
        struct.pack_into('<I',self.m.mem,0x523fb0,handler)
        self.m.hooks[handler]=lambda r:self.events.append(('retry',))

    def inject_null(self,ordinal):
        self.new_null=ordinal
        self.m.hooks[0x515f08]=self.alloc

    def apply(self,data):
        m = self.m
        m.store(MASTERY+0x418,37)
        m.store(STREAM+4,DATA)
        m.store(STREAM+12,len(data))
        m.store(STREAM+16,0,8)
        m.mem[DATA:DATA+len(data)]=data
        m.run(0x4428c0,MASTERY,STREAM)
        check(m.read(MASTERY+0x418)==0,'pending reset')
        return m.read(STREAM+16)

    def rows(self):
        m = self.m
        n,cap,pool,free,head,tail = struct.unpack_from('<iiIiii',m.mem,LIST)
        check(head==(0 if n else -1) and tail==n-1,'used chain')
        check(free==(n if n<cap and self.live.get(pool)==cap*160 else -1),'free head')
        result=[]
        for i in range(self.live.get(pool,0)//160):
            p=pool+160*i
            last = n if i<n else self.live[pool]//160
            check(signed(m.read(p+0x98))==(i+1 if i+1<last else -1),'next')
            check(signed(m.read(p+0x9c))==(i-1 if i<n else -2),'prev')
            if i<n:
                result.append(signed(m.read(p+8)))
        check(len(result)==n,'list length')
        return cap,result

