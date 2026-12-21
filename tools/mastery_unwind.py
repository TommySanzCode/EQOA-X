"""Controlled continuation of CLIENT bad_alloc through exception publication."""
from tools.mastery_pool import MasteryTrace, MASTERY
from tools.map_systems import check

HEAD=0x541378
REGISTRY=0x541390


def frame_index(e):
    """Read the nine table blocks configured by the 00519b74 initializer."""
    check(e.read(0x524574)==0x519b74 and e.read(0x5245b4)==0,'frame table')
    spans=[]
    for slot in range(0x524590,0x5245b4,4):
        pos=e.read(slot)
        while e.read(pos):
            size=e.read(pos)
            check(size%4==0 and 0x523170<=pos<pos+size+4<=0x524554,'frame record')
            if e.read(pos+4):
                cie=pos+4-e.read(pos+4)
                check(cie==e.read(slot) and e.read(cie+4)==0,'shared descriptor')
                pc=e.read(pos+8)
                spans.append((pc,pc+e.read(pos+12),pos))
            pos+=size+4
    return sorted(spans)


class AbortBoundary(Exception):
    """Stop on entry to imported abort. No host abort."""


class ExceptionTrace(MasteryTrace):
    def __init__(self,e):
        super().__init__(e)
        m=self.m
        del m.hooks[0x5176a0]
        m.words.update({x:e.read(x) for x in range(0x515f80,0x519b74,4)})
        check(m.read(REGISTRY)==0 and m.read(HEAD)==0,'fresh image')
        original=m.store

        def store(addr,value,n=4):
            for start,end in ((0x523624,0x523628),(0x541370,0x541384),
                              (0x541800,0x541a00),(0x540380,0x5403a4)):
                if start<=addr<=end-n:
                    m.mem[addr:addr+n]=(value & ((1<<(8*n))-1)).to_bytes(n,'little')
                    return
            original(addr,value,n)

        def abort(r):
            check(r[31]==0x516660,'abort caller')
            raise AbortBoundary()

        def compare(r):
            a,b=r[4:6]
            for i in range(128):
                x,y=m.read(a+i,1),m.read(b+i,1)
                if x!=y or not x:
                    r[2]=x-y
                    return
            raise AssertionError('unexpected RTTI name')

        m.store=store
        m.hooks[0x12de58]=abort
        m.hooks[0x1331c0]=compare
        self.lookup=[]
        m.watch[0x518328]=lambda r:self.lookup.append(r[4])

    def fail(self,packet,ordinal,secondary=0):
        m=self.m
        self.malloc_null=ordinal
        if secondary:
            self.new_null=ordinal+secondary
        try:
            self.apply(packet)
        except AbortBoundary:
            pass
        else:
            raise AssertionError('did not reach abort')
        check(m.read(MASTERY+0x418)==37,'pending marker')
        record=m.read(HEAD)
        if secondary:
            check(not record and not self.lookup and 0x5175c0 in m.visited,'exception storage failure')
            return None
        check(self.lookup==[0x51729c] and 0x5172b8 in m.visited,'empty frame registry')
        obj=m.read(record+8)
        check(self.live[record]==48 and self.live[obj]==4 and m.read(obj)==0x53ffc8,'bad_alloc')
        check(m.mem[0x53ffe0:0x53ffeb]==b'9bad_alloc\x00','type name')
        check([m.read(record+k) for k in (0,4,12,16,20,24,40)]==
              [0x5176e8,0x10004,0x5418e0,0x518dc8,0,0,obj],'exception header')
        return record

    def simulate_catch(self,record):
        """Separate entry-point experiment on the published record."""
        m=self.m
        check(m.run(0x517668)==record and m.read(record+32,8)==1,'begin catch')
        m.run(0x5177e8,record)
        check(not m.read(HEAD) and self.releases[-2:]==[4,48],'end catch')
