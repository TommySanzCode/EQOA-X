"""Run C11 Process against disc BSP and live mesh slots. Compare only after queries finish."""
from collections import Counter
import ctypes as c
from hashlib import sha256
import json
from pathlib import Path
import sys

if not __package__:
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tools.collision_geometry import object_at, parse, translations_at, ZONE_TRANSLATIONS
from tools.contact import Vec
from tools.map_systems import OUT, check
from tools.movement_step import State
from tools.portal import lava_rooms
from tools.process_native import Command, Controller, Frame
from tools.room_trace import LAVA, DIGEST
from tools.scene_disc import load_world
from tools.scene_physics_audit import save
from tools.static_actor import catalogue
from tools.walk_native import Point
from tools.world_query import World, Visit, Observe, library


def report(name):
    return json.loads((OUT/(name+'.json')).read_bytes())


def project(world,data):
    directory = catalogue(data)[0]
    rooms = lava_rooms()
    shifts = translations_at(data,ZONE_TRANSLATIONS)
    table = {}
    for i in (206,491,492,496,929,975,1003):
        key = rooms[i].sprite
        off,size = directory[key]
        pos = object_at(data,object_at(data,off+12)[3])[3]
        check(object_at(data,off)[0]==0x2310 and object_at(data,pos)[3]==off+size,
              'room geometry span')
        g = parse(data,pos,shifts)
        world.bind(0,i,-1,g)
        table[i] = dict(sprite=key,offset=pos,triangles=len(g.triangles),
                        sha256=sha256(g.arrays).hexdigest())
    return table


def dry_event(q,key):
    hit = q[key]
    return dict(kind='solid',start=q['start'],end=q['end'],radius=q['radius'],
                route=q['rooms'],hit=[hit['fraction'],hit['normal'],hit['kind']&0xffffffff,0]
                if hit else None,triangle=[206,hit['index'],hit['strip'],hit['within_strip']]
                if hit else None)


class Audit:
    def __init__(self,lib,part,data):
        self.world = w = World(lib,part)
        self.meshes = project(w,data)
        self.route = []
        self.events = []
        self.counts = Counter()
        self.hits = Counter()
        self.frames = self.steps = self.moves = self.visits = 0
        self.queries = sha256()
        self.initial = w.scene.stamp,w.scene.updates
        w.query.visit = Visit(self.visit)
        w.query.observe = Observe(self.observe)

    def load(self,slots):
        for i in self.meshes:
            self.world.zones[0].rooms[i].slot = slots.get(i,-1)

    def visit(self,_,zone,room):
        self.route.append([zone,room])
        self.visits += 1

    def solid(self,a,b,r,hit):
        route,self.route = self.route,[]
        event = dict(kind='solid',start=list(a),end=list(b),radius=r,route=route,
                     hit=None,triangle=None)
        if hit.reply.hit:
            tri = self.world.meshes[hit.zone,hit.room][0].triangles[hit.triangle]
            event.update(hit=[hit.reply.fraction,list(hit.reply.normal),hit.kind&0xffffffff,
                              hit.slot],triangle=[hit.room,hit.triangle,tri.strip,tri.index])
            self.hits[str(hit.room)] += 1
        return event

    def observe(self,_,kind,a,b,r,h):
        # Diagnostic callbacks have no access to the expected event stream.
        reply = h.contents.reply
        if kind==4:
            event = dict(kind='flags',point=list(a.contents),value=reply.mask)
        elif kind==3:
            event = dict(kind='environment',start=list(a.contents),end=list(b.contents),
                         hit=bool(reply.hit),fraction=reply.fraction,mask=reply.mask)
        else:
            event = self.solid(a.contents,b.contents,r,h.contents)
        self.events.append(event)

    def match(self,expected,dry_steps=0):
        events,self.events = self.events,[]
        check(not self.route,'unused room visits')
        self.queries.update(json.dumps(events,sort_keys=True,separators=(',',':')).encode())
        self.counts.update(q['kind'] for q in events)
        if dry_steps:
            flags = [q['value'] for q in events if q['kind']=='flags']
            check(len(flags)==4*dry_steps and not any(flags),'expected dry samples')
            events = [q for q in events if q['kind']!='flags']
        check(len(events)==len(expected),'event count')
        for a,b in zip(events,expected):
            check(a==b,f'world mismatch {a} vs {b}')

    def cast(self,q):
        args = q['start'],q['end'],q['radius']
        hit = self.world.sweep(*args)
        self.events.append(self.solid(*args,hit))
        self.match([q])
        return hit

    def move(self,feet,target,flags,velocity,result,events,dry=False):
        w = self.world
        state = Controller.start(State(position=feet,floor=feet[1],flags=flags,
                                       velocity=velocity)).walk
        service = w.fresh_service if dry else w.service
        check(w.lib.eqoa_walk_move(state,Point(Vec(*target)),0,service,w.context),'C Move')
        self.match(events,1 if dry else 0)
        for name,ty in state._fields_:
            v = getattr(state,name)
            value = list(v) if ty is Vec else v
            check(value==result[name],f'Move {name}')
        self.moves += 1

    def frame(self,controller,frame,cmd,ms,remote,events,dry=False):
        w = self.world
        rec = Frame()
        service = w.fresh_service if dry else w.service
        check(w.lib.eqoa_walk_process(controller,Command(**cmd),ms,remote,
                                      service,w.context,rec),'C Process')
        self.match(events,rec.count if dry else 0)
        check(controller.state()==State(**frame['state']).rounded(),'Process state')
        check(rec.landing==frame['landing'],'Process landing mask')
        steps = frame.get('substeps',[frame['state']])
        check(len(steps)==rec.count,'Process time slicing')
        for i,step in enumerate(steps):
            check(rec.steps[i].state()==State(**step).rounded(),'Process substep')
        self.steps += rec.count
        self.frames += 1

    def dry(self,base):
        self.load({206:0})
        clipped = 0
        for q in base['queries']:
            self.cast(dry_event(q,'scene'))
            clipped += len(q['rooms'])<q['unclipped']
        walk = base['walk']
        table = {(tuple(q['start']),tuple(q['end']),q['radius']):dry_event(q,'hit')
                 for q in walk['probes']}

        def expected(row):
            return [table[tuple(a),tuple(b),r] for a,b,r in row['requests']]

        for row in walk['moves']:
            self.move(row['start'],row['target'],1,(0,0,0),row['result'],expected(row),True)
        p = walk['moves'][0]['start']
        controller = Controller.start(State(position=p,floor=p[1],flags=1))
        for row in walk['frames']:
            self.frame(controller,row,row['command'],200,False,expected(row),True)
        return dict(casts=len(base['queries']),shortened_visits=clipped,
                    final_feet=list(controller.walk.position))

    def boundaries(self,reference):
        slots = {}
        for room,info in reference['meshes'].items():
            slots[int(room)] = info['slot']
            check(self.meshes[int(room)]['sha256']==info['sha256'],'mesh projection')
        self.load(slots)
        cases = []
        for site in reference['sites']:
            for row in site['samples']:
                self.move(row['feet'],row['feet'],site['start_flags'],(0,1,0),row['move'],
                          row['events'])
            for run in site['runs']:
                p = run['start']
                ctl = Controller.start(State(position=p,floor=p[1],flags=site['start_flags']))
                for frame in run['frames']:
                    self.frame(ctl,frame,run['command'],run['ms'],run['remote'],frame['events'])
                cases.append([site['room'],site['on_floor'],run['remote'],ctl.walk.flags])
        return cases

    def streaming(self,reference):
        schedule = (OUT/'neighbors.json').read_bytes()
        check(sha256(schedule).hexdigest()==reference['schedule_sha256'],'neighbor baseline')
        loader = json.loads(schedule)
        for g in loader['geometry']:
            check(g['sha256']==self.meshes[g['room']]['sha256'],'neighbor geometry')
        ctl = Controller.start(State(**reference['start']))
        rows = []
        check(len(loader['frames'])==len(reference['frames']),'stream length')
        for item,frame in zip(loader['frames'],reference['frames']):
            self.load(dict(zip(loader['rooms'],item['handles'])))
            winners = []
            for q in frame['probes']:
                hit = self.cast(q)
                winners.append([hit.room,hit.triangle] if hit.reply.hit else None)
            self.frame(ctl,frame,reference['command'],reference['ms'],False,frame['events'])
            rows.append(dict(tick=frame['tick'],handles=item['handles'],hits=winners,
                             y=ctl.walk.position[1],flags=ctl.walk.flags))
        return rows

    def environment(self,reference):
        self.load({})
        for item in reference['rays']:
            hit = self.world.env(item['start'],item['end'],item['mask'],item['transition'])
            r = hit.reply
            check([bool(r.hit),r.fraction,r.mask]==item['result'],'environment result')
        histogram = Counter()
        for x in range(4050,8050,100):
            for z in range(4050,5951,100):
                reply = self.world.env((x,200,z),(x,-200,z)).reply
                histogram[str(reply.mask) if reply.hit else 'miss'] += 1
        check(histogram==reference['columns'],'column histogram')
        return dict(rays=len(reference['rays']),columns=histogram)


def audit():
    data = LAVA.read_bytes()
    source = report('scene_physics')
    stream = report('stream_physics')
    dry = report('contact')
    check(source['archive']==stream['archive']==sha256(data).hexdigest()==DIGEST,'archive')
    check(source['linked']==stream['linked']==dry['hashes']['linked.elf'],'linked references')
    with library() as lib:
        a = Audit(lib,load_world(),data)
        environment = a.environment(report('contact_environment'))
        base = a.dry(dry)
        boundary = a.boundaries(source)
        route = a.streaming(stream)
        scene = a.world.scene
        check((scene.stamp,scene.updates)==tuple(x+a.counts['solid'] for x in a.initial),
              'solid query stamps')
        return dict(scope='Native C11 controller and world queries. Loader schedule supplied, no actors.',
                    linked=source['linked'],archive=DIGEST,meshes=a.meshes,
                    environment=environment,dry=base,boundary_final_flags=boundary,
                    stream=route,frames=a.frames,steps=a.steps,direct_moves=a.moves,
                    queries=a.counts,room_visits=a.visits,room_wins=a.hits,
                    events_sha256=a.queries.hexdigest())


if __name__=='__main__':
    result = audit()
    save('world_query',result)
    print(result['frames'],'frames',result['steps'],'steps',result['direct_moves'],'moves',
          result['queries'],result['room_visits'],'room visits')
