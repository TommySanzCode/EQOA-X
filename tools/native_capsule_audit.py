"""Differential C11 sphere, ray, actor and paired movement checks."""
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path
import sys

if not __package__:
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tools import contact, world_query
from tools.character_contact import CharacterWalk, FILTER, handle
from tools.map_systems import OUT, Evidence, check
from tools.movement_step import Input, State
from tools.native_capsule import Combined, ComparedScene, library, local_trials, transformed_trials
from tools.process_native import Command, Controller, Frame
from tools.scene_physics_audit import save


def paired(scene,reference):
    """C executes Process, BSP, contacts, filters and scene placement directly."""
    n = Combined(scene.native.lib,scene.ee.world)
    ee = CharacterWalk(scene)
    poses = [(5434.,22.6875,5296.6),(5434.,22.6875,5295.)]
    states = [State(position=p,flags=1,floor=p[1]).rounded() for p in poses]
    controllers = [Controller.start(s) for s in states]
    for i,p in enumerate(poses):
        scene.place(p,index=i)
        n.place(i,p)
    casts,samples,frames = [],[],[]

    def observe(_,op,a,b,r,result):
        h = result.contents
        v = h.reply
        if op>=3:
            samples.append((op,v.mask))
        else:
            touch = ((v.fraction,tuple(v.normal),h.kind),v.actor,h.slot) if v.hit else None
            casts.append((tuple(a.contents),tuple(b.contents),r,touch))

    n.world.query.observe = world_query.Observe(observe)
    for trial,expected in enumerate(reference):
        i = trial%2 if trial<4 else 1
        cmd = Input(1.,run=True) if i else Input(.25)
        if trial==4:
            old = states[1]
            parked = Controller.from_buffer_copy(controllers[1])
        if trial==5:
            # Same runner pose and controller. The leading sprite stays put.
            states[1] = old
            controllers[1] = parked
            scene.place(old.position,old.angles,index=1)
            n.place(1,old.position,old.angles)
            scene.set_death(True)
            n.actors[0].dead = True
        casts.clear()
        samples.clear()
        scene.solids.clear()
        n.people.excluded = i
        record = Frame()
        check(n.lib.eqoa_walk_process(controllers[i],Command(**asdict(cmd)),200,0,
                                      n.world.fresh_service,n.world.context,record),'C Process')
        state,landing,history = ee.frame_step(states[i],cmd,exclude=i)
        check(scene.solids==casts,'C and EE Process contacts')
        check(samples==[(4,0)]*(4*len(history)),'expected dry point samples')
        check(controllers[i].state()==state and record.landing==landing,'C final motion')
        check([record.steps[j].state() for j in range(record.count)]==history,'C substeps')
        check(state==State(**expected['result']).rounded() and
              [list(s.position) for s in history]==expected['substeps'],'recorded frame')
        states[i] = state
        scene.place(state.position,state.angles,index=i)
        n.place(i,state.position,state.angles)
        check(n.order()==scene.rooms[0,206]==expected['room_206_order'],'occupancy after motion')
        hits = sum(hit is not None and hit[1]>=0 for _,_,_,hit in casts)
        frames.append(dict(actor=i,dead=bool(n.actors[0].dead),position=state.position,
                           flags=state.flags,order=n.order(),contacts=hits,casts=len(casts),
                           samples=len(samples),steps=record.count))
    scene.set_death(False)
    return dict(frames=frames,ee_motion=ee.m.steps)


def seam(scene):
    """A single live character appears in the lists for both 204 and 206."""
    p = 5486.,40.,5295.
    scene.place(p,index=0)
    # Keep the runner out of both room chains for this independent probe.
    scene.place((4600.,-60.,5125.),index=1)
    results = []
    for x,y,r,opt in [(5486.,41.,.6,{}),(5486.5,41.,.6,{}),
                      (5486.,41.,.6,dict(exclude=0)),(5486.,41.,.001,dict(floor=True)),
                      (5486.,41.,0.,{}),(5486.,41.,0.,dict(flags=16)),
                      (5486.,41.,.6,dict(flags=4)),(5486.,49.,.6,dict(flags=4))]:
        before = scene.native.actors[0].stamp
        part,_ = scene.compare((x,y,5293.),(x,y,5297.),r,**opt)
        check(scene.actor_visits==[0,0],'double occupancy')
        results.append(dict(x=x,y=y,radius=r,options=opt,part=part,rooms=scene.visits.copy(),
                            calls=[f'{pc:08x}' for pc,_ in scene.dispatch_c],
                            stamped=before!=scene.native.actors[0].stamp))
    return results


def ordering(scene):
    near,far = (5434.,22.6875,5296.5),(5434.,22.6875,5299.)
    winners = []
    for pair in ((far,near),(near,far),(near,near)):
        for i,p in enumerate(pair):
            scene.place(p,index=i)
        first = scene.rooms[0,206][0]
        leader = first if pair[0]==pair[1] else pair.index(near)
        for excluded,winner in ((None,leader),(leader,1-leader)):
            part,hit = scene.compare((5434.,23.8,5294.5),(5434.,23.8,5301.),.6,exclude=excluded)
            check(part=='side' and scene.ee.read(FILTER+4)==handle(winner),'hit order')
            winners.append(dict(order=scene.rooms[0,206],z=[p[2] for p in pair],
                                excluded=excluded,winner=winner,fraction=hit.fraction))
    return winners


def audit():
    baseline = (OUT/'character_contact.json').read_bytes()
    ref = json.loads(baseline)
    with library() as lib, contact.library() as collision:
        scene = ComparedScene(lib,collision)
        local = local_trials(scene)
        positions = (5434.,22.6875,5297.)
        scene.place(positions)
        for q in ref['casts'][:8]:
            if q['label']=='scaled and tilted':
                scene.place(positions,(.3,.2,.1),1.15)
            part,_ = scene.compare(q['start'],q['end'],q['radius'],**q['options'])
            check(part==q['part'],'reference cast')
        walk = paired(scene,ref['frames'])
        q = ref['casts'][-1]
        scene.place(tuple(ref['frames'][4]['start']),index=1)
        check(scene.compare(q['start'],q['end'],q['radius'],**q['options'])[0]==q['part'],
              'restored contact')
        tilted = transformed_trials(scene)
        winners = ordering(scene)
        overlap = seam(scene)
        return dict(linked=Evidence().hashes['linked.elf'],reference=sha256(baseline).hexdigest(),
                    scope='Two type-5 actors. Supplied ordering and death change. Only 206 terrain.',
                    key=scene.disc.key,local=local,transformed=tilted,walk=walk,
                    nearest=winners,seam=overlap,counts=scene.counts,hits=scene.results,
                    ee_collision=scene.ee.steps,ee_placement=scene.placement.ee.steps,
                    ee_sprite=scene.disc.ee.steps)


if __name__=='__main__':
    report = audit()
    save('native_capsule',report)
    print(report['counts'],report['hits'],report['ee_collision'],'EE collision instructions')
