"""Use the actual parsed neighboring room allocations as the controller's scene."""
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path
import sys

if not __package__:
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tools.collision_geometry_ee import TABLE
from tools.contact import library
from tools.map_systems import Evidence, OUT, check
from tools.movement_step import State, Input
from tools.neighbors import Scheduler
from tools.neighbors_audit import compare, ROUTE
from tools.neighbors_ee import NeighborEE, TARGETS, room, SCENE, COLLIDE, TREES
from tools.room_trace import DIGEST
from tools.scene_physics import ScenePhysics, WALK
from tools.scene_physics_audit import trace, save

PROBES = ((4622.5,5125.),(4624.,5124.),(4624.,5126.))


class StreamingPhysics(ScenePhysics):
    """Separate instruction allowlists, shared writable scene, heap, clock and stack."""
    def __init__(self,lib):
        super().__init__(lib,TARGETS)
        self.scene = SCENE
        self.loader = loader = NeighborEE()
        loader.seed(loader.rooms)
        self.model = Scheduler(loader.rooms,loader.keys,TARGETS)
        self.cases = {i:s.data for i,s in self.surfaces.items()}
        end = TREES + sum(len(t.nodes)+len(t.leaves) for t in (loader.world.tree,loader.zone.tree))
        check(end<=WALK,'controller overlaps tree')
        m = self.ee
        # Discard the private test scene. Only the loader may set room sprite slots.
        m.mem = loader.mem
        m.rooms = {(0,i):room(i) for i in loader.rooms}
        m.tracking = {p+0x20:k for k,p in m.rooms.items()}
        m.translation_copy = COLLIDE+0x90,TABLE,72
        m.init_controller()
        for p in m.rooms.values():
            check(m.read(p+0x68)==0xffffffff,'expected empty actor list')
            m.store(p+0x6c,-1)
        self.resident.clear()

    def advance(self,point,reference):
        frame = compare(self.loader,self.model,self.cases,point)
        # Queries between Stream calls advance the stamps, but should not alter decisions.
        for name,value in frame.items():
            if name!='stamp':
                check(value==reference[name],'interleaved stream changed '+name)
        self.resident = set(frame['resident'])
        for i in self.resident:
            self.surfaces[i].slot = self.ee.read(room(i)+0x1c)
        return frame

    def probe(self,x,z,radius):
        self.cast((x,-50.,z),(x,-80.,z),radius)
        event, = trace(self)
        return event


def audit():
    reference = (OUT/'neighbors.json').read_bytes()
    alone = json.loads(reference)['frames']
    check(len(alone)==len(ROUTE),'loader schedule length')
    start = State(position=(4624.,-66.,5124.),floor=-66.,flags=1)
    state = start
    rows = []
    with library() as lib:
        m = StreamingPhysics(lib)
        for i,z in enumerate(ROUTE):
            frame = m.advance((4600.,-60.,z),alone[i])
            probes = [m.probe(x,z0,r) for x,z0 in PROBES for r in (.6,0.)]
            state = m.frame(state,24,Input(),resume=i>0)
            check(len(m.ee.substeps)==1,'unexpected step count')
            events = list(trace(m))
            for e in probes+events:
                if e['kind']=='solid':
                    check(all(z==0 and j in TARGETS for z,j in e['route']),'outside fixture')
                    if e['hit']:
                        check(e['triangle'][0] in m.resident,'hit evicted room')
            rows.append(dict(tick=i+1,eye=frame['point'],stamp=frame['stamp'],
                             resident=frame['resident'],handles=frame['handles'],
                             probes=probes,state=asdict(state),landing=m.ee.read(WALK+0x118),
                             clock=m.ee.read(WALK+0x130,8),events=events))
        return dict(archive=DIGEST,linked=Evidence().hashes['linked.elf'],
                    schedule_sha256=sha256(reference).hexdigest(),
                    scope='Zone 0, statics and actor update stubbed. Independent eye and feet.',
                    start=asdict(start),command=asdict(Input()),ms=24,rooms=TARGETS,frames=rows,
                    loader_steps=m.loader.steps,physics_steps=m.ee.steps,
                    distinct_pcs=len(m.ee.visited|m.loader.visited))


if __name__=='__main__':
    report = audit()
    save('stream_physics',report)
    print(len(report['frames']),'ticks',report['loader_steps'],'loader instructions',
          report['physics_steps'],'physics instructions')
