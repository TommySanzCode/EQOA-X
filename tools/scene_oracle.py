"""Run original SUPPORT actor transforms, BSP selection and linked list mutations."""
from bisect import bisect_right
import math
import struct
from .pose_oracle import PoseEE, bits, real, SP
from .scene_disc import check, character_box

SCENE, SLOTS, SPRITE, LOC, HPR = 0x1000,0x2000,0x2100,0x2200,0x2210
ACTORS, POOL, ZONES = 0x3000,0x5000,0x10000
TRANSFORM, LOCATION, ANGLES, SCALE = 0x882728,0x8827c0,0x882810,0x882860
UPDATE, PROXY, REMOVE = 0x8878b8,0x887a58,0x887bf8
ENTRIES = (TRANSFORM,LOCATION,ANGLES,SCALE,UPDATE,PROXY,REMOVE,0x887b08,
           0x88c9a8,0x88ca10,0x88ca20,0x8ac548,0x8ac5b0,0x8b0e60,0x8b0eb0,
           0x8ad450,0x8b1530,0x8320e0,0x80ddf8,0x80c680,0x80ca28,0x80b420,
           0x8166b0,0x816bd8,0x882b20,0x882b50,0x887fc0,0x888060)


def actor(i):
    return ACTORS+0x200*i


class SceneEE(PoseEE):
    def __init__(self, evidence, world, capacity=64, count=8, stamp=1, resident=None):
        super().__init__()
        self.words={a:evidence.read(a) for pc in ENTRIES
                    for a in range(pc,evidence.starts[bisect_right(evidence.starts,pc)],4)}
        self.free=[POOL+32*i for i in reversed(range(capacity))]
        self.live=set()
        self.rooms={}
        self.touched=set()
        check(capacity*32<=ZONES-POOL and actor(count)<=POOL,'fixture limits')
        self.store(SCENE+0x48,stamp)
        self.store(SCENE+0x50,ZONES)
        self.store(SCENE+0x3ec,SLOTS)
        self.store(SLOTS,SPRITE)
        for i in range(count):
            self.store(actor(i)+0x98,-1,8)
        self.install_trees(SCENE,world,stamp,resident)
        self.set_box(character_box())

    def install_trees(self,scene,world,stamp,resident=None):
        cursor=ZONES+len(world.zones)*0x250
        def tree(dest, part):
            nonlocal cursor
            meta=(len(part.nodes)//24,cursor,len(part.leaves)//part.stride,cursor+len(part.nodes))
            struct.pack_into('<4I',self.mem,dest,*meta)
            for data in part.nodes,part.leaves:
                check(cursor+len(data)<SP-0x10000,'tree scratch capacity')
                self.mem[cursor:cursor+len(data)]=data
                cursor+=len(data)
        tree(scene+4+0x34,world.tree)
        for z, zone in enumerate(world.zones):
            if resident is not None and z not in resident:
                continue
            slot=ZONES+z*0x250
            tree(slot+0x44,zone.tree)
            self.store(slot+0x60,cursor)
            for j in range(zone.room_count):
                check(cursor+120<SP-0x10000,'room scratch capacity')
                self.rooms[z,j]=cursor
                self.store(cursor+0x20,stamp-1)
                self.store(cursor+0x68,-1,8)
                cursor+=120
        self.tracking={v+0x20:k for k,v in self.rooms.items()}

    def set_box(self,bounds):
        struct.pack_into('<6f',self.mem,SPRITE+8,*bounds)
        self.run(0x8166b0,SPRITE+0x20,SPRITE+8)

    def store(self,addr,value,n=4):
        if hasattr(self,'tracking') and addr in self.tracking:
            self.touched.add(self.tracking[addr])
        super().store(addr,value,n)

    def service(self,pc,r,f):
        if pc==0x126368:
            f[0]=bits(math.cos(real(f[12])))
        elif pc==0x8e0938:
            check(r[4]==32,'occupancy allocation size')
            r[2]=self.free.pop() if self.free else 0
            if r[2]:
                self.live.add(r[2])
        elif pc==0x8e08c0:
            self.live.remove(r[4])
            self.free.append(r[4])
        else:
            super().service(pc,r,f)

    def move(self,index,operation,p,h,s):
        struct.pack_into('<3f',self.mem,LOC,*p)
        struct.pack_into('<3f',self.mem,HPR,*h)
        ptr=actor(index)
        args={TRANSFORM:(HPR,LOC),LOCATION:(LOC,),ANGLES:(HPR,),SCALE:(),
              UPDATE:(),PROXY:(),REMOVE:()}[operation]
        if operation==PROXY:
            struct.pack_into('<3f',self.mem,ptr+0x44,*p)
        return self.run(operation,SCENE,ptr,*args,f12=s)

    def node(self,address):
        check(address in self.live,'dangling occupancy pointer')
        z,r,a=struct.unpack_from('<HHI',self.mem,address)
        check((a-ACTORS)%0x200==0,'actor address')
        return z,r,(a-ACTORS)//0x200

    def chain(self,head,link,empty=0xffffffff):
        result=[]
        current=self.read(head)
        previous=empty
        while current!=empty:
            check(len(result)<len(self.live),'occupancy cycle')
            result.append(self.node(current))
            check(self.read(current+link+4)==previous,'reverse link')
            previous,current=current,self.read(current+link)
        check(self.read(head+4)==previous,'tail')
        return result

    def records(self):
        records=self.chain(SCENE+0x3dc,0x18,0)
        check(len(records)==self.read(SCENE+0x3d8)==len(self.live),'list size')
        return records
