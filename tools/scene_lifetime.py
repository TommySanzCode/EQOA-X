"""Create and release actors with the original VIList and retained sprite path."""
import struct
from .scene_oracle import SceneEE,SCENE,SPRITE,actor,LOC,HPR
from .scene_disc import check
from .visibility_ee import SIMPLE

# Constructor/destructor, virtual sprite policy, scene list and actor entry points.
RANGES=((0x831fd8,0x8320e0),(0x80d8e8,0x80d90c),(0x8994f0,0x8994f8),
        (0x88b5e0,0x88b5e8),(0x88b600,0x88b780),(0x882230,0x882548),
        (0x8825b8,0x882728),(0x87fbf0,0x87fd24),(0x887d90,0x887e10))


class LifetimeEE(SceneEE):
    def __init__(self,evidence,world,capacity=32,count=6):
        super().__init__(evidence,world,capacity,count)
        self.words.update({pc:evidence.read(pc) for a,b in RANGES for pc in range(a,b,4)})
        self.unused=[actor(i) for i in reversed(range(count))]
        self.allocated=set()
        self.store(SPRITE+4,1)  # keep a caller-owned reference during the experiment
        self.store(SPRITE+0x38,-1)
        self.store(SPRITE+0x3c,SIMPLE)
        check(self.read(SIMPLE+0x14)==evidence.read(SIMPLE+0x14)==0x8994f0,'simple sprite policy')

    def service(self,pc,r,f):
        if pc==0x8e0938 and r[4]==0xb0:
            check(self.unused,'actor test capacity')
            address=self.unused.pop()
            self.mem[address:address+0xb0]=b'\xcd'*0xb0
            self.allocated.add(address)
            r[2]=address
        elif pc==0x8e08c0 and r[4] in self.allocated:
            self.allocated.remove(r[4])
            self.unused.append(r[4])
        else:
            super().service(pc,r,f)

    def create(self,pos,hpr=(0.,0.,0.),scale=1.,proxy_key=None,rgba=(42,119,224,255)):
        struct.pack_into('<3f',self.mem,LOC,*pos)
        struct.pack_into('<3f',self.mem,HPR,*hpr)
        if proxy_key is None:
            return self.run(0x882230,SCENE,LOC,HPR,0,f12=scale)
        self.mem[0x2280:0x2284]=bytes(rgba)
        return self.run(0x8823d0,SCENE,LOC,HPR,proxy_key,0x2280,f12=scale)

    def release(self,handle):
        check(handle in self.allocated,'invalid handle in fixture')
        return self.run(0x8825b8,SCENE,handle)

    def handles(self):
        p=self.run(0x882658,SCENE)
        out=[]
        while p!=-1:
            check(p in self.allocated and p not in out,'list corruption')
            check(self.read(p+0xa4)==(out[-1] if out else 0),'actor back link')
            out.append(p)
            p=self.run(0x8826a8,SCENE,p)
        check(self.run(0x882638,SCENE)==len(out)==len(self.allocated),'actor count')
        return out
