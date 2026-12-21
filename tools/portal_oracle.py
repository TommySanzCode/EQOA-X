"""Execute linked room records, clip stack, and recursive VIZone render/query words."""
from collections import Counter
import struct

from .map_systems import Evidence,check
from .pose_oracle import PoseEE,bits
from .room_trace import PARSER,FILE,READ,RoomEE
from .portal import Traversal,traverse

ZONE, SCENE, VIEW, CAMERA, STACK = 0x1200, 0x3000, 0x1700, 0x1800, 0x1b00
ROOMS, LINKS, HEAP = 0x10000, 0x60000, 0x70000
ENTRIES, POINTS, PLANES, TEMP = 0xb0000, 0xc0000, 0xd0000, 0xf0000
RANGES = (
    (0x854ff8,0x855258), (0x8b5b50,0x8b5c18), (0x8b5ce8,0x8b6098),
    (0x80b950,0x80bab0), (0x8144c0,0x8145d0), (0x816c28,0x816cd0),
    (0x83b270,0x83b898), (0x83bd88,0x83c160), (0x83c250,0x83c2a8),
    (0x8b10d0,0x8b1530), (0x8b38d0,0x8b3bcc),
)


class PortalEE(PoseEE):
    def __init__(self, evidence=None):
        super().__init__()
        e = evidence or Evidence()
        self.words = {pc:e.read(pc) for a,b in RANGES for pc in range(a,b,4)}
        self.services, self.flags, self.file_stack = Counter(), {}, []
        self.store(PARSER+0x24,FILE)
        self.store(ZONE+0x60,ROOMS)
        self.store(SCENE+0x544,1)
        self.store(VIEW+4,SCENE)
        self.record = False

    def verify_record(self,data,room):
        self.data,self.heap = data,HEAP
        self.mem[ROOMS:ROOMS+0x78] = bytes(0x78)
        RoomEE.parse(self,0x854ff8,room.offset,ROOMS)
        check(self.read(ROOMS)==room.flags|2 and self.read(ROOMS+0x28)==room.sprite and
              self.read(ROOMS+0x30)==room.palette, "room flags or resource keys")
        check(struct.unpack_from('<6f',self.mem,ROOMS+4)==room.bounds, "room bbox")
        check(self.read(ROOMS+0x4c)==len(room.portals),"portal count")
        index = 0
        for j,p in enumerate(room.portals):
            addr = self.read(ROOMS+0x5c)+32*j
            check(struct.unpack_from('<4f4I',self.mem,addr)==
                  (*p.plane,index,len(p.vertices),p.target,0),f"portal record at {room.offset} + {j}")
            for v in p.vertices:
                check(struct.unpack_from('<3f',self.mem,self.read(ROOMS+0x60)+12*index)==v,"room vertex")
                index += 1
        check(index==self.read(ROOMS+0x54), "vertex count")
        self.data = None

    def store(self,addr,value,n=4):
        if getattr(self,'record',False):
            if addr in self.flags:
                edge = self.flags[addr]
                self.trace.events.append(('enter' if value&1 else 'leave',*edge))
            if addr==STACK and value>self.read(STACK):
                offset = ENTRIES+16*(value-1)
                np,ip,nv,iv = struct.unpack_from('<4I',self.mem,offset)
                check(np+ip<=4096 and nv+iv<=4096, "clip fixture capacity")
                planes = tuple(struct.unpack_from('<4f',self.mem,PLANES+16*i) for i in range(ip,ip+np))
                points = tuple(struct.unpack_from('<3f',self.mem,POINTS+12*i) for i in range(iv,iv+nv))
                self.trace.volumes.append((planes,points))
        super().store(addr,value,n)

    def service(self,pc,r,f):
        if pc in READ or pc in (0x8073a8,0x8076c8,0x8e0ad8):
            return RoomEE.service(self,pc,r,f)
        r[2] = 0
        if pc in (0x8ab928,0x8add90):
            self.trace.events.append(('world',self.read(STACK)))
            r[2] = self.world_result
        elif pc==0x87fd28:
            check(r[4]==SCENE and r[5]==CAMERA and r[7]==1, "sprite args")
            self.trace.sprites.append(r[6])
            self.trace.events.append(('sprite',r[6]))
        elif pc in (0x885da0,0x886fb0):
            check(r[4]==SCENE and (r[5]==CAMERA and r[7]==STACK if pc==0x885da0
                                 else r[6]==VIEW+8 and r[7]==0x4444), "actor args")
            handle = r[6 if pc==0x885da0 else 5]
            self.trace.actors.append(handle)
            offset = ENTRIES+16*(self.read(STACK)-1)
            np,ip = struct.unpack_from('<2I',self.mem,offset)
            self.trace.actor_planes.append(tuple(struct.unpack_from('<4f',self.mem,PLANES+16*i)
                                                 for i in range(ip,ip+np)))
            self.trace.events.append(('actor',handle))
            if handle==self.actor_failure:
                r[2] = -1
        elif pc not in (0x119a70,0x81c828,0x822028):
            raise AssertionError(f'unknown portal call {pc:x} from {r[31]-8:x}')

    def setup_rooms(self,rooms,actors,loaded):
        edge,link = HEAP,LINKS
        self.flags.clear()
        for index,room in rooms.items():
            addr = ROOMS+index*0x78
            check(ROOMS<=addr and addr+0x78<=LINKS,"room index")
            resident = loaded is None or index in loaded
            struct.pack_into('<I6fi', self.mem,addr,room.flags if resident else room.flags|2,
                             *room.bounds,index if resident else -1)
            self.store(addr+0x24,0)
            self.store(addr+0x4c,len(room.portals))
            vert = edge+32*len(room.portals)
            self.store(addr+0x5c,edge)
            self.store(addr+0x60,vert)
            first = 0
            for j,p in enumerate(room.portals):
                self.flags[edge+28] = (index,j)
                struct.pack_into('<4f4I',self.mem,edge,*p.plane,first,len(p.vertices),p.target,0)
                for v in p.vertices:
                    struct.pack_into('<3f',self.mem,vert,*v)
                    vert += 12
                edge += 32
                first += len(p.vertices)
            edge = vert
            tail = addr+0x68
            for handle in actors.get(index,()):
                self.store(tail,link)
                self.store(link+4,handle)
                tail = link+0x10
                link += 0x18
            self.store(tail,-1)
        check(link<=HEAP and edge<=ENTRIES,"room test capacity")

    def walk(self,rooms,start,eye,actors=None,query=False,radius=1000.,planes=(),
             forward=(1.,0.,0.),far=(0.,0.,0.,-1.),block_world=False,loaded=None,
             actor_failure=None,world_result=0):
        self.actor_failure,self.world_result = actor_failure,world_result
        self.trace = Traversal()
        self.setup_rooms(rooms,actors or {},loaded)
        if query:
            struct.pack_into('<4f4I',self.mem,VIEW+8,*eye,radius,0x4444,0x5555,STACK,0)
            self.store(VIEW+0x34,int(block_world))
        else:
            struct.pack_into('<4I',self.mem,VIEW+8,0x5555,CAMERA,0x9000,STACK)
            self.store(VIEW+0x28,int(block_world))
            self.store(VIEW+0x34,bits(radius))
            struct.pack_into('<4f',self.mem,CAMERA+4,radius,*forward)
            struct.pack_into('<3f',self.mem,CAMERA+0x1c,*eye)
            struct.pack_into('<4f',self.mem,CAMERA+0x1a0,*far)
        struct.pack_into('<13I',self.mem,STACK,1,0,ENTRIES,0,0,POINTS,len(planes),0,PLANES,
                         0,TEMP,0,TEMP+0x10000)
        struct.pack_into('<4I',self.mem,ENTRIES,len(planes),0,0,0)
        for i,p in enumerate(planes):
            struct.pack_into('<4f',self.mem,PLANES+16*i,*p)
        self.record = True
        try:
            self.trace.status = self.execute(start,query)
        finally:
            self.record = False
        self.trace.depth = self.read(STACK)
        self.trace.active = {k for a,k in self.flags.items() if self.read(a)&1}
        if not self.trace.status:
            check(self.read(STACK+12)==0 and self.read(STACK+24)==len(planes),"clip restoration")
        return self.trace

    def execute(self,start,query):
        return self.run(0x8b38d0 if query else 0x8b10d0,ZONE,start,VIEW)


def compare(cpu,rooms,start,eye,**kw):
    expected = traverse(rooms,start,eye,**kw)
    seen = cpu.walk(rooms,start,eye,**kw)
    for field in vars(expected):
        a,b = getattr(expected,field),getattr(seen,field)
        if a!=b:
            raise AssertionError(f'{field} at room {start}: expected {a}, observed {b}')
    return seen

