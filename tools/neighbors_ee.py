"""Replay linked VIScene::Stream and VILoader on the LAVASTM zone 0 tree."""
import struct
from bisect import bisect_right
from .collision_geometry_ee import GeometryEE, COLLIDE, POOL
from .collision_geometry import translations_at, ZONE_TRANSLATIONS
from .room_trace import (LAVA, ZONE, SCENE, FILE, DICT, RASTER, DIRECTORY, SPRITES,
                         PALS, PRIMS, READ, check, object_at)
from .map_systems import Evidence
from .portal import read_table, ROOM_TABLES
from .scene_disc import load_world

WORLD = SCENE+4
ROOMS, TREES = 0x190000, 0x1b0000
LOADER, TICKETS, INDEX, EYE = 0x181000,0x182000,0x183000,0x184000
FILES, STAGING = 0x185000,0x300000
FILE_ID = 0
TARGETS = (491, 496, 492)
RANGES = ((0x881be8,0x881e80),(0x8acb60,0x8ad010),(0x8b1b30,0x8b1f10),
          (0x8b2258,0x8b2718),(0x80b950,0x80bab0),(0x8b5ce8,0x8b6098),
          (0x816c28,0x816cd0),(0x8144c0,0x8145d0),(0x86c140,0x86c2c0),
          (0x86c520,0x86c808),(0x86c918,0x86ca50),(0x86cb18,0x86cbd8),
          (0x86d5a8,0x86ec30),(0x802e70,0x802e78),(0x84d810,0x84d900),
          (0x881f88,0x882230),(0x87fc18,0x87fd24),(0x8a5868,0x8a58f8),
          (0x8aa598,0x8aa678),(0x800738,0x8008d0),(0x801218,0x8017e8))
RELEASE = (0x88e3c0,0x81f5e0,0x826cb8,0x826d38,0x88e0b0,0x8994c0,
           0x88acf8,0x889540)


def room(i):
    return ROOMS+120*i


class NeighborEE(GeometryEE):
    def __init__(self, e=None):
        e = e or Evidence()
        data = LAVA.read_bytes()
        super().__init__(e, data, translations_at(data,ZONE_TRANSLATIONS))
        self.words.update((pc,e.read(pc)) for lo,hi in RANGES for pc in range(lo,hi,4))
        self.words.update((pc,e.read(pc)) for start in RELEASE
                          for pc in range(start,e.starts[bisect_right(e.starts,start)],4))
        self.events = []
        self.world = load_world()
        self.zone = self.world.zones[0]
        self.rooms = read_table(data,ROOM_TABLES[0])
        self.keys = {k:(p,n) for p,n,k in struct.iter_unpack(
            '<QII',data[DIRECTORY+16:object_at(data,DIRECTORY)[3]])}
        pos = TREES
        for addr,tree in ((WORLD+0x34,self.world.tree),(ZONE+0x44,self.zone.tree)):
            raw = tree.nodes+tree.leaves
            struct.pack_into('<4I',self.mem,addr,len(tree.nodes)//24,pos,
                             len(tree.leaves)//tree.stride,pos+len(tree.nodes))
            self.mem[pos:pos+len(raw)] = raw
            pos += len(raw)
        self.store(WORLD+0x4c,ZONE)
        self.store(WORLD+0x44,10)
        self.store(SCENE+0x4b9c,DICT)
        self.store(SCENE+0x4ba8,COLLIDE)
        struct.pack_into('<6f',self.mem,ZONE+0x2c,*self.zone.bounds)
        self.store(ZONE+0x60,ROOMS)
        self.store(ZONE+0x5c,len(self.rooms))
        self.store(COLLIDE+0x21c,0)
        for table in (POOL,SPRITES,PALS,PRIMS):
            for j in range(8):
                self.store(table+12*j+4,j+1 if j<7 else -1)
        for pool in (SCENE+0x3e4,RASTER+0x4be4,RASTER+0x4b78):
            self.store(pool+12,0)
        self.store(LOADER,1)
        self.store(LOADER+4,FILES)
        self.store(LOADER+0x680,self.run(0x86d5d0,LOADER+0x684))
        self.store(LOADER+0x6b8,0x100000)
        self.store(LOADER+0x6bc,STAGING)
        struct.pack_into('<6i', self.mem,LOADER+0x684,0,32,TICKETS,0,-1,-1)
        struct.pack_into('<5i', self.mem,LOADER+0x69c,0,32,INDEX,0,1)
        self.run(0x86d978,LOADER+0x684,0)
        self.run(0x86de50,LOADER+0x69c,1)
        struct.pack_into('<9f',self.mem,SCENE+0x2a48,30.,15.,15.,10.,100.,30.,15.,15.,10.)
        self.ready = True
        self.kb = 3000
        self.loaded_records = set()
        self.observers = {
            0x8b1d50: lambda r,f:self.events.append(('leaf',r[5])),
            0x8b1dc4: lambda r,f:self.events.append(('box',r[19],f[0])),
            0x8b2258: lambda r,f:self.events.append(('in',r[5])),
            0x8b2558: lambda r,f:self.events.append(('halt',r[5])),
            0x8b2698: lambda r,f:self.events.append(('out',r[5])),
            0x86c520: lambda r,f:self.events.append(('load',r[6]&0xffffffff,r[7],r[8])),
            0x86c6d8: lambda r,f:self.events.append(('release',r[5])),
        }

    def seed(self, indices):
        for i in indices:
            if i in self.loaded_records:
                continue
            self.loaded_records.add(i)
            for off in (0x1c,0x2c,0x34,0x68):
                self.store(room(i)+off,-1)
            self.parse(0x854ff8,self.rooms[i].offset,room(i))
            check(self.read(room(i))==self.rooms[i].flags|2,"room initial state")

    def service(self, pc, r, f):
        a,b,c,d = r[4:8]
        r[2] = 0
        if pc==0x801d18:
            r[2] = self.kb
        elif pc==0x8e0880:
            value = struct.unpack('<f',struct.pack('<I',f[12]))[0]
            r[2] = struct.unpack('<Q',struct.pack('<d',value))[0]
        elif pc==0x131470:
            self.events.append(('diagnostic',a))
        elif pc in (0x8b2718,0x8b2aa0,0x8b2bd8):
            self.events.append(({0x8b2718:'statics_in',0x8b2aa0:'statics_halt',
                                 0x8b2bd8:'statics_out'}[pc], b))
        elif pc==0x888060:
            self.events.append(('update',))
        elif pc in (0x8e0a60,0x8e08c0):
            self.events.append(('free',a))
        elif pc==0x8deaa8:
            r[2] = a%b
        elif pc==0x803018:
            check(a==FILES, "loader file handle")
            r[2] = int(self.ready)
        elif pc==0x802e78:
            check(a==FILES and c==STAGING and b%2048==d%2048==0, "aligned read")
            self.read_offset,self.read_size = b,d
            self.events.append(('read',self.read(LOADER+0x680),b,d))
        elif pc==0x806368:
            check(a==LOADER+8 and STAGING<=b and b+c<=STAGING+self.read_size, "object range")
            self.pos = self.read_offset+b-STAGING
            self.expected_end = self.pos+c
            key = self.read(TICKETS+56*self.read(LOADER+0x680)+8)
            check(self.keys[key]==(self.pos,c), "resource directory result")
            self.events.append(('open',key))
        elif pc==0x806558:
            check(b==0xab4f, "file type")
        elif pc==0x806550:
            r[2] = 0xab4f
        elif pc==0x806548:
            r[2] = 1
        elif pc==0x806468:
            check(self.pos==self.expected_end and not self.file_stack, "finished object")
        else:
            if pc in (0x8e0938,0x8e0ad8):
                check(self.heap+a<COLLIDE, "fixture heap limit")
            if a==LOADER+8 and (pc in READ or pc in (0x8073a8,0x8076c8,0x806650,0x806630,0x807d78)):
                r[4] = FILE
            super().service(pc,r,f)
            r[4] = a

    def frame(self,point,ready=True):
        self.events = []
        self.ready = ready
        struct.pack_into('<3f',self.mem,EYE,*point)
        status = self.run(0x881be8,SCENE,EYE,LOADER,FILE_ID,step_limit=5000000)
        return status
