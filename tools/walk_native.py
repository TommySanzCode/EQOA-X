"""Replay ordered scene replies from linked Move and Process against portable C11."""
from collections import Counter
import ctypes as c
import itertools
import json
import math
from pathlib import Path
import sys

if not __package__:
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tools.actor_motion_walk import environment_bits, integrate
from tools.contact import library, F, Vec
from tools.map_systems import OUT, check
from tools.movement import f, shift, vec
from tools.movement_step import Input, State, apply_inputs
from tools.scene_physics_audit import save


class Point(c.Structure):
    _fields_ = [('v',Vec)]


class Walk(c.Structure):
    _fields_ = [('position',Vec),('velocity',Vec),('acceleration',Vec),
                ('flags',c.c_uint32),('floor',F),('normal',Vec),('offset',F),
                ('lower',Vec),('upper',Vec)]


class Reply(c.Structure):
    _fields_ = [('hit',c.c_int),('fraction',F),('normal',Vec),
                ('actor',c.c_int32),('mask',c.c_uint32)]


Query = c.CFUNCTYPE(c.c_int,c.c_void_p,c.c_int,c.POINTER(Vec),c.POINTER(Vec),F,c.POINTER(Reply))
KINDS = ('travel','floor','clearance','transition','sample')


def configure(lib):
    lib.eqoa_walk_move.argtypes = [c.POINTER(Walk),Point,c.c_int,Query,c.c_void_p]
    lib.eqoa_walk_move.restype = c.c_int
    lib.eqoa_walk_environment.argtypes = [c.c_uint32]*4
    lib.eqoa_walk_environment.restype = c.c_uint32


class Replay:
    def __init__(self,lib):
        self.lib = lib
        configure(lib)
        self.queries = Counter()
        self.steps = Counter()

    def service(self,label,events):
        calls = list(events)
        errors = []
        floor = True

        @Query
        def query(_,kind,a,b,r,out):
            nonlocal floor
            try:
                q = calls.pop(0)
                ans = out.contents
                if q['kind']=='solid':
                    role = 0 if q['radius']==f(.6) else 1 if floor else 2
                    if role==1:
                        floor = False
                    expected = role,q['start'],q['end'],q['radius']
                    hit = q['hit']
                    if hit:
                        ans.hit,ans.fraction,ans.normal[:] = 1,hit[0],hit[1]
                        ans.actor = hit[4] if len(hit)>4 else -1
                elif q['kind']=='environment':
                    expected = 3,q['start'],q['end'],0.
                    ans.hit,ans.fraction = q['hit'],q['fraction']
                else:
                    floor = True
                    expected = 4,q['point'],q['point'],0.
                    ans.mask = q['value']
                actual = kind,list(a.contents),list(b.contents),r
                check(actual==expected,f'{label} query {actual} vs {expected}')
                self.queries[KINDS[kind]] += 1
                return 1
            except Exception as error:
                # Exceptions must never escape a ctypes callback.
                errors.append(error)
                return 0

        return query,errors,calls

    def compare(self,label,s,target,result,events,remote=False):
        w = Walk(Vec(*s.position),Vec(*s.velocity),Vec(*s.acceleration),
                 s.flags,s.floor,Vec(*s.normal),s.offset)
        query,errors,calls = self.service(label,events)
        ok = self.lib.eqoa_walk_move(w,Point(Vec(*target)),remote,query,None)
        if errors:
            raise errors[0]
        check(ok and not calls,'unconsumed '+label+' queries')
        for name,ty in w._fields_:
            if name in result:
                v = getattr(w,name)
                actual = list(v) if ty is Vec else v
                check(actual==result[name],f'{label} {name} {actual} vs {result[name]}')
        self.steps[label] += 1

    def frames(self,label,state,frames,command,ms,remote=False):
        for frame in frames:
            state = apply_inputs(state.rounded(),Input(**command))
            events = iter(frame['events'])
            remaining = ms
            for result in frame.get('steps',frame.get('substeps',[frame['state']])):
                chunk = min(remaining,200 if remote else 32)
                remaining -= chunk
                dt = f(chunk*f(.001))
                target,velocity = integrate(state.position,state.velocity,state.acceleration,
                                            chunk,state.flags)
                offset = math.copysign(min(f(.6),max(0.,f(abs(state.offset)-f(6.*dt)))),state.offset)
                calls = []
                for q in events:
                    calls.append(q)
                    if len(calls)>=4 and calls[-4]['kind']=='flags':
                        break
                initial = State(position=state.position,velocity=velocity,flags=state.flags,
                                acceleration=state.acceleration,floor=state.floor,offset=offset)
                self.compare(label,initial,target,result,calls,remote)
                state = State(**result).rounded()
            check(remaining==0 and not list(events),'frame coverage')
            state = State(**frame['state']).rounded()

    def direct(self,base):
        probes = {(tuple(q['start']),tuple(q['end']),q['radius']):q['hit'] for q in base['probes']}
        for move in base['moves']:
            start,result = move['start'],move['result']
            calls = []
            for a,b,r in move['requests']:
                hit = probes[tuple(a),tuple(b),r]
                calls.append(dict(kind='solid',start=a,end=b,radius=r,
                                  hit=[hit['fraction'],hit['normal']] if hit else None))
            center = shift(result['position'],f(1.2))
            calls.extend(dict(kind='flags',point=list(shift(center,dy)),value=0)
                         for dy in (0.,f(.1),-f(.1),-f(1.2)))
            self.compare('dry controls',State(position=start,floor=start[1],flags=1),
                         move['target'],result,calls)


def audit():
    def read(name):
        return json.loads((OUT/(name+'.json')).read_bytes())

    with library(walk=True) as lib:
        replay = Replay(lib)
        for args in itertools.product(range(16),repeat=4):
            check(lib.eqoa_walk_environment(*args)==environment_bits(*args),'environment mask')
        replay.direct(read('contact')['walk'])
        for site in read('scene_physics')['sites']:
            for sample in site['samples']:
                p = sample['feet']
                s = State(position=p,velocity=(0.,1.,0.),flags=site['start_flags'],floor=p[1])
                replay.compare('boundary',s,p,sample['move'],sample['events'])
            for run in site['runs']:
                p = run['start']
                state = State(position=p,flags=site['start_flags'],floor=p[1])
                replay.frames('remote' if run['remote'] else 'local',state,
                              run['frames'],run['command'],run['ms'],run['remote'])
        route = read('stream_physics')
        replay.frames('stream',State(**route['start']),route['frames'],route['command'],route['ms'])
        floor = read('static_floor')
        for case in floor['cases'].values():
            replay.frames('static',State(**case['start']),case['before']+case['after'],
                          floor['command'],floor['ms'])
        return dict(scope='Host Move against recorded replies. Frame integration supplied by Python.',
                    steps=replay.steps,queries=replay.queries,environment_combinations=65536)


if __name__=='__main__':
    report = audit()
    save('walk_native',report)
    print(report)
