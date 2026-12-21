"""Compare the C host lists with three guest list orders and the EE transform."""
import ctypes as c
import os
import shutil
import struct
import subprocess
from contextlib import contextmanager
from tempfile import TemporaryDirectory

from .scene_disc import ROOT, check, character_box
from .scene_oracle import (SceneEE, SCENE, TRANSFORM, UPDATE, ANGLES, LOCATION,
                           SCALE, PROXY, REMOVE, actor, SP)

U,I,F,P = c.c_uint32,c.c_int32,c.c_float,c.POINTER


class Split(c.Structure):
    _fields_=[('plane',F*4),('child',U*2)]


class Tree(c.Structure):
    _fields_=[('count',U),('leaves',U),('nodes',P(Split)),('targets',P(U))]


class Chain(c.Structure):
    _fields_=[('head',I),('tail',I)]


class Room(c.Structure):
    _fields_=[('stamp',U),('actors',Chain)]


class Zone(c.Structure):
    _fields_=[('tree',Tree),('count',U),('rooms',P(Room))]


class Placement(c.Structure):
    _fields_=[('location',F*3),('hpr',F*3),('scale',F),('matrix',F*16),
              ('sphere',F*4),('corners',F*24),('rooms',Chain)]


class Link(c.Structure):
    _fields_=[('zone',U),('room',U),('actor',U),('next_actor',I),('prev_actor',I),
              ('next_room',I),('prev_room',I),('next',I),('prev',I)]


class State(c.Structure):
    _fields_=[('world',Tree),('zone_count',U),('actor_count',U),('capacity',U),
              ('zones',P(Zone)),('actors',P(Placement)),('links',P(Link)),
              ('all',Chain),('available',I),('count',U),('stamp',U),('updates',U)]


@contextmanager
def library():
    with TemporaryDirectory() as tmp:
        name=os.path.join(tmp,'scene.dll' if os.name=='nt' else 'scene.so')
        cc=os.environ.get('CC') or shutil.which('clang') or shutil.which('cc') or r'C:\msys64\mingw64\bin\clang.exe'
        mode=['-Wl,--export-all-symbols'] if os.name=='nt' else ['-fPIC']
        subprocess.run([cc,'-std=c11','-O2','-ffp-contract=off','-Wall','-Wextra','-Werror',
                        '-pedantic','-shared','-Iinclude',*mode,'src/eqoa_scene.c','-o',name,'-lm'],
                       cwd=ROOT,check=True)
        lib=c.CDLL(name)
        try:
            for fn,args in [(lib.eqoa_scene_init,[P(State)]),(lib.eqoa_scene_update,[P(State),U,P(F)]),
                            (lib.eqoa_scene_proxy,[P(State),U]),(lib.eqoa_scene_remove,[P(State),U]),
                            (lib.eqoa_scene_find,[P(Tree),P(F),P(U)])]:
                fn.restype=I
                fn.argtypes=args
            yield lib
        finally:
            if os.name=='nt':
                import _ctypes
                _ctypes.FreeLibrary(lib._handle)


def tree(part):
    n=len(part.nodes)//24
    keys=part.targets()
    return Tree(n,len(keys),(Split*n).from_buffer_copy(part.nodes),(U*len(keys))(*keys))


def state(lib,world,capacity=64,count=8,stamp=1):
    zones=(Zone*len(world.zones))()
    for i,z in enumerate(world.zones):
        zones[i]=Zone(tree(z.tree),z.room_count,(Room*z.room_count)())
    s=State(tree(world.tree),len(zones),count,capacity,zones,
            (Placement*count)(),(Link*capacity)(),stamp=stamp)
    check(lib.eqoa_scene_init(s)==0,'init')
    return s


def chain(s,container,kind=''):
    current,prev=container.head,-1
    out=[]
    while current!=-1:
        check(0<=current<s.capacity and len(out)<s.count,'host list bounds')
        node=s.links[current]
        check(getattr(node,'prev'+kind)==prev,'host back link')
        out.append((node.zone,node.room,node.actor))
        prev,current=current,getattr(node,'next'+kind)
    check(prev==container.tail,'host tail')
    return out


class Comparison:
    def __init__(self,lib,evidence,world,capacity=64,count=8,stamp=1,resident=None):
        self.lib=lib
        self.ee=SceneEE(evidence,world,capacity,count,stamp,resident)
        self.host=state(lib,world,capacity,count,stamp)
        self.bounds=(F*6)(*character_box())
        self.seen=set()
        self.n=0

    def set_box(self,box):
        self.bounds[:]=box
        self.ee.set_box(box)

    def check_links(self):
        s,m=self.host,self.ee
        expected=m.records()
        check(chain(s,s.all)==expected and s.count==len(expected),'global order')
        check((s.stamp,s.updates)==(m.read(SCENE+0x48),m.read(SCENE+0x544)),'counters')
        for i in range(s.actor_count):
            links=m.chain(actor(i)+0x98,8)
            check(links==[e for e in expected if e[2]==i] and
                  links==chain(s,s.actors[i].rooms,'_room'),'per-actor order')
        self.seen.update((z,r) for z,r,_ in expected)
        self.seen.update(m.touched)
        for z,r in self.seen:
            room=s.zones[z].rooms[r]
            guest=m.rooms[z,r]
            check(room.stamp==m.read(guest+0x20),'room stamp')
            links=m.chain(guest+0x68,16)
            check(links==[e for e in expected if e[:2]==(z,r)] and
                  links==chain(s,room.actors,'_actor'),'per-room order')
        self.seen={(z,r) for z,r,_ in expected}
        m.touched.clear()
        return expected

    def move(self,i,p=(0,0,0),h=(0,0,0),scale=1.,op=TRANSFORM):
        s,m=self.host,self.ee
        a=s.actors[i]
        rc=m.move(i,op,p,h,scale)
        if op in (LOCATION,TRANSFORM,PROXY): a.location[:]=p
        if op in (ANGLES,TRANSFORM): a.hpr[:]=h
        if op in (SCALE,TRANSFORM): a.scale=scale
        if op==REMOVE:
            got=self.lib.eqoa_scene_remove(s,i)
        elif op==PROXY:
            got=self.lib.eqoa_scene_proxy(s,i)
        else:
            got=self.lib.eqoa_scene_update(s,i,self.bounds)
            ptr=actor(i)
            check(bytes(a.matrix)==m.mem[ptr:ptr+64],'object-to-world')
            check(bytes(a.sphere)==m.mem[ptr+0x88:ptr+0x98],'center/radius')
            check(bytes(a.location)+bytes(a.hpr)+struct.pack('<f',a.scale)==m.mem[ptr+0x44:ptr+0x60],
                  'committed transform')
            start=SP-0xe0-(0 if op==UPDATE else 0x10)
            check(bytes(a.corners)==m.mem[start:start+96],'ordered corners')
        check(rc==got,'return status')
        self.n+=1
        return got,self.check_links()
