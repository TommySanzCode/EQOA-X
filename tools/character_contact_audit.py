"""Generate reproducible paired character movement and collision results."""
from dataclasses import asdict
import json
import sys

from tools.character_contact import CharacterScene, CharacterWalk, RESOURCE
from tools import contact, scene_compare
from tools.map_systems import OUT, check
from tools.movement_step import Input, State
from tools.scene_disc import character_box


def report(scene):
    walk = CharacterWalk(scene)
    origin = (5434.,22.6875,5297.)
    casts = []

    def query(label,a,b,r,**options):
        part,hit = scene.compare(a,b,r,**options)
        casts.append(dict(label=label,start=a,end=b,radius=r,options=options,part=part,
                          hit=hit._asdict() if hit else None,
                          dispatch=[f'{pc:08x}' for pc,_ in scene.dispatch]))

    scene.place(origin)
    a,b = (5434.,23.8875,5295.),(5434.,23.8875,5300.)
    query('ray',a,b,0.)
    query('sphere',a,b,.6)
    query('self',a,b,.6,exclude=0)
    query('flag four',a,b,.6,flags=4)
    query('flag sixteen',a,b,.6,flags=16)
    top,base = (5434.,28.,5297.),(5434.,22.,5297.)
    query('top',top,base,.001)
    query('floor filter',top,base,.001,floor=True)
    scene.place(origin,(.3,.2,.1),1.15)
    query('scaled and tilted',a,b,.6)
    check([item['part'] for item in casts] == [None,'side',None,None,None,'top',None,'side'],
          'character contact classification')

    leader = State(position=(5434.,22.6875,5296.6),flags=1,floor=22.6875)
    runner = State(position=(5434.,22.6875,5295.),flags=1,floor=22.6875)
    scene.place(leader.position)
    scene.place(runner.position,index=1)
    frames = []

    def advance(index,state,cmd):
        updated,landing,history = walk.frame_step(state,cmd,exclude=index)
        touched = [s for s in walk.casts if s[3]]
        scene.place(updated.position,updated.angles,index=index)
        frames.append(dict(actor=index,leader_dead=scene.dead,start=state.position,
                           command=asdict(cmd),duration_ms=200,result=asdict(updated),
                           landing=landing,substeps=[s.position for s in history],
                           room_206_order=scene.rooms[0,206],queries=len(walk.casts),
                           character_hits=len(touched),
                           first_contact=touched[0][4]._asdict() if touched else None))
        return updated

    for _ in range(2):
        leader = advance(0,leader,Input(.25))
        runner = advance(1,runner,Input(1.,run=True))
    # Hold the leading pose fixed and replay the same runner input with either state.
    blocked = advance(1,runner,Input(1.,run=True))
    scene.place(runner.position,runner.angles,index=1)
    scene.set_death(True)
    crossing = advance(1,runner,Input(1.,run=True))
    check(blocked.position == runner.position and blocked.flags & 2, 'expected obstruction')
    check(crossing.position[2] > leader.position[2] and not crossing.flags & 2, 'death state')
    scene.place(runner.position,runner.angles,index=1)
    scene.set_death(False)
    query('restored',a,b,.6,exclude=1)
    check(casts[-1]['part']=='side', 'restored contact')
    return dict(scope='Two projected sprites in LAVASTM 0:206 with its room mesh. Controlled '
                      'sequential inputs and SetDeath. No static placements or live session.',
                archive='DATA/CHAR.ESF',offset=RESOURCE,key=scene.disc.key,
                bounds=character_box(),capsule=asdict(scene.capsule),
                casts=casts,frames=frames,
                counts=dict(queries=sum(frame['queries'] for frame in frames),
                            substeps=sum(len(frame['substeps']) for frame in frames),
                            motion=walk.m.steps,collision=scene.ee.steps,
                            placement=scene.placement.ee.steps,sprite=scene.disc.ee.steps))


def audit():
    with contact.library() as lib, scene_compare.library() as placement:
        return report(CharacterScene(lib,placement))


if __name__ == '__main__':
    result = audit()
    path = OUT/'character_contact.json'
    data = (json.dumps(result,indent=2)+'\n').encode()
    if '--write' in sys.argv and not path.exists():
        with path.open('xb') as out:
            out.write(data)
    check(path.read_bytes() == data, 'character report changed')
    print(result['counts'])
