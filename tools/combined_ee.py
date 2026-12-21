"""Integrated VIScene::Stream, static replacement, occupancy, and collision fixture."""
from bisect import bisect_right
import struct

from .map_systems import Evidence, check
from .scene_disc import load_world
from .static_actor import catalogue, PARSER, ZONES, FLUSH
from .static_contact import LiveRoom, SCENE
from .scene_oracle import LOC, HPR, TRANSFORM
from .neighbors_ee import (RANGES, RELEASE, LOADER, TICKETS, INDEX, EYE, FILES, STAGING)
from .room_trace import LAVA, READ, FILE
from .portal import read_table, ROOM_TABLES

STREAM = 0x881be8
REFS = 0x184800
ACTORS = 0x1a0000
EXTRA = ((0x86c4f0,0x86c520),(0x8587a0,0x858b30),(0x84ba98,0x84bc38),
         (0x84c0d8,0x84c0e8),(0x84c1d8,0x84c400),(0x8460c0,0x8465f0),
         (0x846d88,0x846fb8),(0x84dd38,0x84e0d0),
         (0x83d220,0x83d888),(0x8406d8,0x8406e0),(0x8407e0,0x841348),
         (0x842b40,0x844550),(0x861df0,0x862200),(0x8672c0,0x867c78),
         (0x80c160,0x80c4f0),(0x8a8e80,0x8a9560),(0x83fd68,0x83fe28),
         (0x841a10,0x841c80),(0x864a30,0x864b68),(0x87ffe8,0x880168),
         (0x88a9e0,0x88aa50),(0x88afc0,0x88b1c8),(0x889820,0x8898a8))
IO = {*READ,0x8073a8,0x8076c8,0x806630,0x806650,0x807d78,0x807bb0,0x807df8}


class CombinedEE(LiveRoom):
    def __init__(self,e=None):
        e = e or Evidence()
        data = LAVA.read_bytes()
        super().__init__(e,load_world(),data)
        self.directory,table,_,self.statics,self.types = catalogue(data)
        self.headers = read_table(data,ROOM_TABLES[0])
        # Do not use the old placement-only fixture's 0x3000 actor area.
        # It overlaps the radial settings at scene + 0x2a48.
        self.unused = [ACTORS+0x200*i for i in reversed(range(48))]
        struct.pack_into('<6i',self.mem,SCENE+0x414,0,1,REFS,0,-1,-1)
        self.store(REFS+4,-1)
        self.words.update((a,e.read(a)) for lo,hi in (*RANGES,*EXTRA)
                          for a in range(lo,hi,4))
        self.words.update((a,e.read(a)) for pc in RELEASE
                          for a in range(pc,e.starts[bisect_right(e.starts,pc)],4))
        struct.pack_into('<6f',self.mem,ZONES+0x2c,*self.world.zones[0].bounds)
        self.parse(0x8558b0,table,ZONES+0x6c)
        self.special = {}
        for i,header in self.headers.items():
            p = self.rooms[0,i]
            for off in (0x1c,0x2c,0x34,0x38):
                self.store(p+off,-1)
            self.parse(0x854ff8,header.offset,p)
            for offset in (0,16):
                entry = self.read(ZONES+0x70)+32*i+offset
                off,n = self.read(entry,8),self.read(entry+8)
                if off!=0xffffffffffffffff:
                    self.special[off,n] = i,offset
        self.store(LOADER,1)
        self.store(LOADER+4,FILES)
        self.store(LOADER+0x680,self.run(0x86d5d0,LOADER+0x684))
        self.store(LOADER+0x6b8,0x100000)
        self.store(LOADER+0x6bc,STAGING)
        struct.pack_into('<6i',self.mem,LOADER+0x684,0,32,TICKETS,0,-1,-1)
        struct.pack_into('<5i',self.mem,LOADER+0x69c,0,32,INDEX,0,1)
        self.run(0x86d978,LOADER+0x684,0)
        self.run(0x86de50,LOADER+0x69c,1)
        struct.pack_into('<9f',self.mem,SCENE+0x2a48,30.,15.,15.,10.,100.,30.,15.,15.,10.)
        self.store(SCENE+0x444,-1)
        self.store(SCENE+0x544,1)
        self.events = []
        self.observers = {
            0x86c520:lambda r,f:self.events.append(('load',r[6]&0xffffffff,r[7],r[8])),
            0x86c6d8:lambda r,f:self.events.append(('release',r[5])),
            0x8878b8:lambda r,f:self.events.append(('update',r[5])),
            FLUSH:lambda r,f:self.events.append(('flush',self.read(SCENE+0x44c))),
            0x888308:lambda r,f:self.events.append(('replace',r[5])),
            0x8825b8:lambda r,f:self.events.append(('destroy',r[5])),
        }

    def service(self,pc,r,f):
        a,b,c,d = r[4:8]
        r[2] = 0
        if pc==0x801d18:
            r[2] = 3000
        elif pc==0x8deaa8:
            r[2] = a%b
        elif pc==0x803018:
            check(a==FILES,'loader file')
            r[2] = int(self.available)
        elif pc==0x802e78:
            check(a==FILES and c==STAGING and b%2048==d%2048==0,'aligned read')
            self.read_offset,self.read_size = b,d
            self.events.append(('read',self.read(LOADER+0x680),b,d))
        elif pc==0x806368:
            check(a==LOADER+8 and STAGING<=b and b+c<=STAGING+self.read_size,'object range')
            self.pos = self.read_offset+b-STAGING
            self.expected_end = self.pos+c
            key = self.read(TICKETS+56*self.read(LOADER+0x680)+8)
            if key:
                check(self.directory[key]==(self.pos,c),'zone directory')
            else:
                check((self.pos,c) in self.special,'room actor directory')
            self.events.append(('open',key,self.pos,c))
        elif pc==0x806558:
            check(b==0xab4f,'file type')
        elif pc==0x806550:
            r[2] = 0xab4f
        elif pc==0x806548:
            r[2] = 1
        elif pc==0x806468:
            check(self.pos==self.expected_end and not self.file_stack,'object extent')
        elif pc==0x8e0938 and a in (0x1210,0x1c):
            check(self.heap+a<LOADER,'character memory')
            self.allocs.add(self.heap)
            r[2] = self.heap
            self.heap += (a+15)&~15
        elif pc==0x8076c8 and self.file_stack[-1][0]==0xc320:
            check(not self.read(SCENE+0x4ba0) and self.pos+2088==self.file_stack[-1][3],
                  'volume texture omitted without raster')
            self.pos = self.file_stack.pop()[3]
        elif a==LOADER+8 and pc in IO:
            r[4] = FILE
            try:
                super().service(pc,r,f)
            finally:
                r[4] = a
        else:
            super().service(pc,r,f)

    def tick(self,x,available=True,y=48.,z=5295.):
        self.available = available
        self.events.clear()
        struct.pack_into('<3f',self.mem,EYE,x,y,z)
        rc = self.run(STREAM,SCENE,EYE,LOADER,0,step_limit=9000000)
        check(rc==0 and self.heap<LOADER and not self.read(SCENE+0x44c),'Stream failed')
        return list(self.events)

    def node(self,address):
        check(address in self.live,'dangling room link')
        z,i,p = struct.unpack_from('<HHI',self.mem,address)
        check(p in self.allocated and (p-ACTORS)%0x200==0,'released actor in list')
        return z,i,(p-ACTORS)//0x200

    def character_source(self,disc):
        """Use actual constructors, an empty ref map and projected collision state."""
        ref = self.run(0x87ffe8,SCENE,1)
        slot = self.run(0x87f998,SCENE,5,1)
        check(ref==0 and slot>=0,'character pool')
        p = self.sprite(slot)
        check(self.read(p+0x3c)==0x906d78 and self.read(p+4)==1,'source policy')
        self.store(p+0x180,ref)
        for lo,hi in ((8,0x20),(0x1148,0x116c)):
            self.mem[p+lo:p+hi] = disc.ee.mem[disc.ptr+lo:disc.ptr+hi]
        self.run(0x8166b0,p+32,p+8)
        return slot

    def place(self,position,hpr=(0.,0.,0.),scale=1.,*,source=None,actor=None):
        struct.pack_into('<3f',self.mem,LOC,*position)
        struct.pack_into('<3f',self.mem,HPR,*hpr)
        if actor is None:
            actor = self.run(0x882230,SCENE,LOC,HPR,source,f12=scale)
            check(actor in self.allocated,'create character actor')
            slot = self.read(actor+0x60)
            p = self.sprite(slot)
            parent = self.sprite(source)
            check(slot!=source and self.read(p+0x38)==source and
                  self.mem[p+0x1148:p+0x116c]==self.mem[parent+0x1148:parent+0x116c],
                  'character copy')
        else:
            check(actor in self.allocated and
                  self.run(TRANSFORM,SCENE,actor,HPR,LOC,f12=scale)==0,'character transform')
        return actor
