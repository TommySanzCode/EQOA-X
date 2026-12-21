"""Compare the C11 walk controller with linked Process frames and recorded queries."""
from collections import Counter
import ctypes as c
from dataclasses import asdict
import json
from pathlib import Path
from random import Random
import sys

if not __package__:
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools import walk_native as native
from tools.contact import F, Vec, library
from tools.map_systems import OUT, check
from tools.movement_report import GROUND, planes
from tools.movement_step import Input, State, StepWalk
from tools.scene_physics_audit import save


class Controller(c.Structure):
    _fields_ = [('walk',native.Walk),('angles',Vec),('spin',Vec),('torque',Vec),
                ('target',F),('locomotion',c.c_uint32)]

    @classmethod
    def start(cls,s):
        w = native.Walk(Vec(*s.position),Vec(*s.velocity),Vec(*s.acceleration),
                        s.flags,s.floor,Vec(*s.normal),s.offset)
        return cls(w,Vec(*s.angles),Vec(*s.spin),Vec(*s.torque),s.target,s.locomotion)

    def state(self):
        w = self.walk
        return State(tuple(w.position),tuple(self.angles),tuple(w.velocity),tuple(self.spin),
                     tuple(w.acceleration),tuple(self.torque),w.flags,w.floor,
                     self.locomotion,w.offset,tuple(w.normal),self.target)


class Command(c.Structure):
    _fields_ = [('forward',F),('side',F),('turn',F),('pitch',F),('run',c.c_int)]


class Frame(c.Structure):
    _fields_ = [('steps',Controller*7),('count',c.c_uint),('landing',c.c_uint)]


class FrameReplay(native.Replay):
    def __init__(self,lib):
        super().__init__(lib)
        lib.eqoa_walk_process.argtypes = [c.POINTER(Controller),c.POINTER(Command),c.c_int,
                                          c.c_int,native.Query,c.c_void_p,c.POINTER(Frame)]
        lib.eqoa_walk_process.restype = c.c_int
        self.frames = Counter()
        self.codes = Counter()

    def advance(self,label,controller,cmd,ms,remote,callback,state,steps,landing):
        record = Frame()
        command = Command(**asdict(cmd)) if cmd else None
        ok = self.lib.eqoa_walk_process(controller,command,ms,remote,callback,None,record)
        check(ok,label+' query failed')
        check(landing==record.landing and len(steps)==record.count,label+' landing or duration')
        for i,expected in enumerate(steps):
            actual = record.steps[i].state()
            check(actual==expected,f'{label} step {i}: {actual} vs {expected}')
            self.codes[actual.locomotion] += 1
        check(controller.state()==state,f'{label} result {controller.state()} vs {state}')
        self.frames[label] += 1
        self.steps[label] += record.count

    def route(self,label,initial,rows,cmd,ms,remote=False):
        controller = Controller.start(initial)
        for frame in rows:
            callback,errors,remaining = self.service(label,frame['events'])
            steps = frame.get('steps',frame.get('substeps',[frame['state']]))
            try:
                self.advance(label,controller,cmd,ms,remote,callback,
                             State(**frame['state']).rounded(),[State(**s).rounded() for s in steps],
                             frame['landing'])
            finally:
                if errors:
                    raise errors[0]
            check(not remaining,'unconsumed frame requests')

    def seeded(self):
        rng = Random(19)
        ee = StepWalk()
        ground = planes(GROUND)

        def v():
            return tuple(rng.uniform(-2,2) for _ in range(3))

        for i in range(100):
            flags = rng.choice([0,1,3,4,8,16,32,0x100,0x800,0x2001,0x1000])
            state = State(position=(0,.01,0),angles=v(),flags=flags,velocity=v(),
                          spin=v(),torque=v(),offset=rng.uniform(-1,1))
            cmd = Input(*v()[:2],rng.randrange(2),*v()[:2])
            ms = rng.choice([0,1,32,33,64,198,201,500])
            samples = rng.choice([(0,0,0,0),(1,0,1,0)])
            remote = bool(i%2)
            final,landing,history = ee.compare_process(state,ms,ground,cmd=cmd,remote=remote,
                                                        samples=samples)
            contacts,points = [],[]
            # The transition service returns a miss. Both implementations use
            # the same plane and synthetic samples in this separate test.
            @native.Query
            def query(_,role,a,b,r,out):
                if role==4:
                    out.contents.mask = samples[len(points)%4]
                    points.append(tuple(a.contents))
                elif role!=3:
                    cast = tuple(a.contents),tuple(b.contents),r
                    contacts.append(cast)
                    hit = ground(*cast)
                    if hit:
                        out.contents.hit = 1
                        out.contents.fraction = hit[0]
                        out.contents.normal[:] = hit[1]
                return 1

            self.advance('seeded',Controller.start(state),cmd,ms,remote,query,final,history,landing)
            check(contacts==ee.contacts and points==ee.environment,'synthetic query order')
        return ee.m.steps


def audit():
    def read(name):
        return json.loads((OUT/(name+'.json')).read_bytes())

    with library(walk=True) as lib:
        replay = FrameReplay(lib)
        for site in read('scene_physics')['sites']:
            for run in site['runs']:
                p = run['start']
                s = State(position=p,flags=site['start_flags'],floor=p[1])
                replay.route('remote' if run['remote'] else 'local',s,run['frames'],
                             Input(**run['command']),run['ms'],run['remote'])
        route = read('stream_physics')
        replay.route('stream',State(**route['start']),route['frames'],
                     Input(**route['command']),route['ms'])
        floor = read('static_floor')
        for case in floor['cases'].values():
            replay.route('static',State(**case['start']),case['before']+case['after'],
                         Input(**floor['command']),floor['ms'])
        executed = replay.seeded()
        return dict(scope='C11 Process with recorded scene replies plus synthetic plane tests.',
                    frames=replay.frames,steps=replay.steps,recorded_queries=replay.queries,
                    locomotion=replay.codes,seeded_instructions=executed)


if __name__=='__main__':
    report = audit()
    save('process_native',report)
    print(report)
