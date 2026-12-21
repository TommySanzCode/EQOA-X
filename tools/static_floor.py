"""Run the original walk controller on live static sprites through their release."""
from dataclasses import asdict
from pathlib import Path
import sys

if not __package__:
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tools import contact, scene_compare, static_contact
from tools.contact_scene import TRANSLATIONS
from tools.map_systems import check, Evidence
from tools.movement_step import State, Input
from tools.room_trace import DIGEST
from tools.scene_physics import ScenePhysics, WALK, vec, bits, real
from tools.scene_physics_audit import save, trace


class StaticPhysics(ScenePhysics):
    def __init__(self,lib,sl):
        super().__init__(lib,[206])
        self.room = q = static_contact.RoomComparison(lib,sl)
        q.proxies()
        q.resources()
        q.finish()
        self.scene = static_contact.SCENE
        m = self.ee
        m.words.update(q.ee.words)
        check(q.ee.heap<WALK,'controller memory overlap')
        m.mem = q.ee.mem
        m.rooms = q.ee.rooms
        m.tracking = q.ee.tracking
        m.translation_copy = static_contact.COLLIDE+0x90,TRANSLATIONS,72
        m.init_controller()
        m.actor_slots = {(obj.pointer,obj.slot) for obj in q.actors}

    def sweep(self,start,end,radius):
        start,end,radius = vec(start),vec(end),real(bits(radius))
        route,best,obj = self.room.predict(start,end,radius)
        hit = source = None
        if best:
            slot = obj.slot if obj else self.room.room_slot
            hit = best.fraction,best.normal,best.kind&0xffffffff,slot
            if obj:
                hit += (obj.pointer,)
            source = ('actor',obj.ordinal,best.index) if obj else ('room',206,best.index)
        self.triangles.append(source)
        self.expected.append(('solid',start,end,radius,route,hit))
        if best:
            return best.fraction,best.normal,obj.pointer if obj else -1

    def remove(self):
        self.room.teardown()
        self.ee.actor_slots.clear()


def audit():
    e = Evidence()
    with contact.library() as lib, scene_compare.library() as sl:
        m = StaticPhysics(lib,sl)
        cpu = m.ee
        q = m.room
        cases = {}
        saved = {}
        command = Input()

        def advance(state,resume):
            state = m.frame(state,96,command,resume=resume)
            return state,dict(state=asdict(state),clock=cpu.read(WALK+0x130,8),
                              landing=cpu.read(WALK+0x118),steps=list(map(asdict,cpu.substeps)),
                              events=list(trace(m)))

        # Three independent trials at one scratch address. Only controller bytes
        # are switched. The scene, its stamps, pools and room links stay live.
        for j in (8,9,3):
            obj = q.actors[j]
            x,y,z = q.records[j].placement[:3]
            initial = q.vertical(j,0.)
            check(initial['winner']==j,'supporting sprite')
            p = vec((x,y+6-initial['hit']['fraction']*8+.1,z))
            state = State(position=p,floor=p[1])
            case = cases[j] = dict(key=obj.key,actor=obj.pointer,slot=obj.slot,
                                   ray=initial,start=asdict(state),before=[],after=[])
            for i in range(3):
                state,row = advance(state,i>0)
                case['before'].append(row)
                check(state.flags==1 and [t[1] for t in m.triangles if t]==[j]*3,
                      'actor floor contact')
            saved[j] = state,bytes(cpu.mem[WALK:WALK+0x200])

        m.remove()
        check(cpu.mem[WALK:WALK+0x200]==saved[3][1],'unload changed controller')
        for j in (3,8,9):
            state,raw = saved[j]
            if j!=3:
                cpu.mem[WALK:WALK+0x200] = raw
            for i in range(7 if j==3 else 2):
                state,row = advance(state,True)
                cases[j]['after'].append(row)
                check(all(not t or t[0]=='room' for t in m.triangles),'stale actor floor')
            check(state.flags==0x401,'expected terrain floor')
        q.release_room()
        return dict(linked=e.hashes['linked.elf'],archive=DIGEST,
                    scope='Room 206 only. Supplied placement lifecycle and clock. No character actors.',
                    command=asdict(command),ms=96,cases=cases,stages=q.phase,
                    loader_steps=q.ee.steps,physics_steps=cpu.steps,
                    distinct_pcs=len(cpu.visited|q.ee.visited))


if __name__=='__main__':
    report = audit()
    save('static_floor',report)
    print(report['loader_steps'],'scene and setup instructions',report['physics_steps'],
          'physics instructions',report['distinct_pcs'],'distinct PCs')
