"""Trace original room streaming across two resident zone trees at X 6000."""
from dataclasses import asdict
from hashlib import sha256
import json
import math
from pathlib import Path
import struct
import sys

if not __package__:
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tools.collision_geometry import object_at, translations_at
from tools.combined_ee import CombinedEE, ZONES, SCENE
from tools.combined_scene import Scene, PhysicsEE, NONE, COLLIDE, TRANSLATIONS
from tools.map_systems import OUT, Evidence, check
from tools.movement_step import State, Input
from tools.native_capsule import library
from tools.portal import read_table
from tools.room_trace import DIGEST
from tools.scene_physics_audit import save
from tools.world_query_seam import PAIR

TABLE = 0xb8000


class ZoneLoader(CombinedEE):
    """Supply zone 1 metadata in the same layout as zone 0."""
    def __init__(self,e):
        super().__init__(e)
        data = self.data
        check(sha256(data).hexdigest()==DIGEST,'LAVASTM version')
        zone = self.world.zones[1]
        base = ZONES+0x250
        directory = object_at(data,zone.room_table)[3]
        tag,_,_,end = object_at(data,directory)
        raw = data[directory+16:end]
        check(tag==0x9000 and TABLE+len(raw)<0xc0000,'zone 1 resource table')
        self.mem[TABLE:TABLE+len(raw)] = raw
        self.headers1 = read_table(data,zone.room_table)
        self.keys = [t[j].sprite for j,t in zip(PAIR,[self.headers,self.headers1])]
        # Only the two tested room resources may be opened by the file service.
        secondary = {k:(p,n) for p,n,k in struct.iter_unpack('<QII',raw)}
        check(self.keys[1] not in self.directory,'ambiguous terrain key')
        self.directory = {self.keys[0]:self.directory[self.keys[0]],
                          self.keys[1]:secondary[self.keys[1]]}
        struct.pack_into('<6f',self.mem,base+0x2c,*zone.bounds)
        self.shifts = [translations_at(data,object_at(data,z.tree.offset)[3])
                       for z in self.world.zones[:2]]
        check(all(len(t)==6 for t in self.shifts),'expected six shifts')
        for j,v in enumerate(self.shifts[1]):
            struct.pack_into('<3f',self.mem,TRANSLATIONS+0x100+12*j,*v)
        self.store(base+0x54,len(self.shifts[1]))
        self.store(base+0x58,TRANSLATIONS+0x100)
        self.store(base+0x5c,zone.room_count)
        self.store(base+0x64,len(secondary))
        self.store(base+0x68,TABLE)
        self.parse(0x8558b0,end,base+0x6c)
        for j,header in self.headers1.items():
            p = self.rooms[1,j]
            for off in (0x1c,0x2c,0x34,0x38):
                self.store(p+off,-1)
            self.parse(0x854ff8,header.offset,p)
        self.store(SCENE+0x2a68,0)  # isolate terrain from static requests


class ZonePhysics(PhysicsEE):
    def __init__(self):
        super().__init__()
        self.copies = []

    def service(self,pc,r,f):
        if pc!=0x1309bc:
            return super().service(pc,r,f)
        dest,src,n = r[4:7]
        check(src in (TRANSLATIONS,TRANSLATIONS+0x100) and
              (dest,n)==(COLLIDE+0x90,72),'zone translations')
        self.copies.append((src-TRANSLATIONS)//0x100)
        self.mem[dest:dest+n] = self.mem[src:src+n]
        r[2] = dest


class Crossing(Scene):
    loader_class = ZoneLoader
    physics_class = ZonePhysics

    def compare(self):
        order = [z for q in self.p.calls if q[0]=='solid' for z,j in q[4]]
        check(order==self.p.copies,'zone translation order')
        self.p.copies.clear()
        super().compare()

    def stream(self,x,y=55.,ready=True):
        m = self.ee
        events = m.tick(x,ready,y,5300.)
        self.host.stamp += 1
        self.host.updates += 1
        current = {(z,j):m.read(p+0x1c) for (z,j),p in m.rooms.items()
                   if m.read(p+0x1c)!=NONE}
        check(set(current)<=set(enumerate(PAIR)),'unexpected resident')
        for z,j in enumerate(PAIR):
            slot = current.get((z,j),-1)
            if slot<0:
                self.world.zones[z].rooms[j].slot = -1
                self.resident.pop(z,None)
            elif z not in self.resident:
                key = m.keys[z]
                ptr = m.sprite(slot)
                check(m.read(ptr)==key,'terrain key')
                m.validate_resource(slot,m.directory[key][0],m.shifts[z])
                self.world.bind(z,j,slot,m.geometry[ptr])
                self.resident[z] = slot
            else:
                check(slot==self.resident[z],'reassigned live terrain')
        self.verify_lists()
        h = self.cast((6000.,65.,5300.),(6000.,40.,5300.),0.)
        return dict(eye=[x,y,5300.],ready=ready,events=events,
                    slots=[self.resident.get(z) for z in range(2)],
                    winner=[h.zone,h.room,h.slot,h.reply.fraction] if h.reply.hit else None)


def audit():
    ref = json.loads((OUT/'world_query_seam.json').read_bytes())
    with library() as lib:
        s = Crossing(lib)
        linked = Evidence().hashes['linked.elf']
        check((ref['archive'],ref['linked'])==(DIGEST,linked),'seam reference version')
        rows = []
        def tick(*args):
            row = s.stream(*args)
            rows.append(row)
            return row

        for _ in range(3):
            tick(5980.)
        for ready in [True,False,True,True]:
            tick(5998.,55.,ready)
        for direction in (1,-1):
            reference = ref['east' if direction==1 else 'west']['frames']
            state = State(position=(6000.-2*direction,54.126,5300.),floor=54.126,
                          flags=1,angles=(math.pi/2*direction,0,0))
            s.place('runner',state.position,state.angles)
            s.start('runner',state)
            for i in range(4):
                row = tick(s.control.state().position[0])
                result,landing,calls = s.frame(200,Input(forward=1.,run=True))
                check(json.loads(json.dumps(asdict(result)))==reference[i]['state'] and
                      landing==reference[i]['landing'] and len(calls)==reference[i]['queries'],
                      'supplied and streamed terrain comparison')
                row.update(direction=direction,position=result.position,flags=result.flags,
                           landing=landing,queries=len(calls),
                           links=[(z,r) for z,r,_ in s.ee.records()])
            if direction==1:
                tick(6020.)
                tick(6020.,126.)
                for _ in range(3):
                    tick(6000.)
        s.release('runner')
        s.ee.store(SCENE+0x2a60,0)
        tick(6000.,175.)
        s.finish()
        return dict(archive=DIGEST,linked=linked,
                    keys=s.ee.keys,rows=rows,counts=s.counts,
                    instructions=dict(scene=s.ee.steps,physics=s.p.steps))


if __name__=='__main__':
    result = audit()
    save('stream_seam',result)
    print(result['counts'],result['instructions'])
