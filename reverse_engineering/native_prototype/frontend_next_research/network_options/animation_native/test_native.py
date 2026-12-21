"""Native scheduler versus source-executed operation sequences and boundaries."""
from pathlib import Path
import ctypes as c,hashlib,json,os,random,subprocess,sys,unittest
HERE=Path(__file__).resolve().parent;CONTRACT=HERE.parent/'animation_contract'
sys.path.insert(0,str(CONTRACT))
from test_original_animation import Harness,POOL,LOCKS,BLOCKED,START,TICK,END,TOTAL,put,get
from model import record,u,s
U=c.c_uint32;I=c.c_int32;P=c.c_void_p;B=c.c_bool
class Geo(c.Structure):_fields_=[('x',I),('y',I),('width',I),('height',I)]
class Prop(c.Structure):_fields_=[('key',U),('value',I)]
GEOMETRY=c.CFUNCTYPE(B,P,U,c.POINTER(Geo));PROPERTIES=c.CFUNCTYPE(B,P,U,c.POINTER(Prop),U)
CALLBACK=c.CFUNCTYPE(B,P,U,U,c.POINTER(U));RELEASE=c.CFUNCTYPE(B,P);ENABLE=c.CFUNCTYPE(B,P,B)
class Services(c.Structure):_fields_=[('geometry',GEOMETRY),('properties',PROPERTIES),('callback',CALLBACK),('release',RELEASE),('enable',ENABLE)]
class Storage(c.Structure):_fields_=[('records',(U*45)*256),('locks',c.c_uint8*256),('blocked',U)]
DLL=None;DLL_DIRECTORY=None;CHECKS=0
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def compile_host():
    global DLL,DLL_DIRECTORY
    out=HERE/'host';out.mkdir(exist_ok=True);compiler=Path('C:/msys64/mingw64/bin/g++.exe')
    env=dict(os.environ);env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    args=[str(compiler),'-std=c++17','-O2','-Wall','-Wextra','-Werror','-fno-fast-math','-ffp-contract=off','-fstack-usage',
        '-static-libgcc','-static-libstdc++','-shared',str(HERE/'animation.cpp'),str(HERE/'bridge.cpp'),'-o',str(out/'animation.dll')]
    r=subprocess.run(args,env=env,capture_output=True,text=True);(out/'compile.log').write_text(r.stdout+r.stderr);r.check_returncode()
    DLL_DIRECTORY=os.add_dll_directory(str(compiler.parent))
    DLL=c.CDLL(str(out/'animation.dll'))
    for name,args,result in [('anim_create',[c.POINTER(Services),P],P),('anim_destroy',[P],None),('anim_enqueue',[P,P,c.POINTER(I)],U),
        ('anim_tick',[P],U),('anim_rebind',[P,c.POINTER(Services),P],U),('anim_storage',[P],c.POINTER(Storage)),('anim_status',[P],U),
        ('anim_fade',[I,I,c.POINTER(I),c.POINTER(I)],U),('anim_make',[P,U,U,I,I,I,I,I,I,I],None)]:
        f=getattr(DLL,name);f.argtypes=args;f.restype=result
class Native:
    def __init__(self,geometry):
        self.geometry=geometry.copy();self.events=[];self.callbacks={};self.fault=None;self.pointer=None
        self.fail_geometry=False;self.fail_properties=False;self.fail_callback=False;self.fail_release=False;self.fail_enable=False
        def protected(fn):
            def invoke(*args):
                try:return fn(*args)
                except BaseException as error:self.fault=error;return False
            return invoke
        def geo(_,target,out):
            if self.fail_geometry:return False
            g=self.geometry[target];out[0]=Geo(*g);return True
        def props(_,target,values,count):
            if self.fail_properties:return False
            items=tuple((values[i].key,values[i].value) for i in range(count));self.events.append(('properties',target,items))
            g=list(self.geometry[target])
            for key,value in items:
                if key in (9,11,14,16):g[(9,11,14,16).index(key)]=value
            self.geometry[target]=tuple(g);return True
        def callback(_,address,target,w):
            if self.fail_callback:return False
            self.events.append(('callback',address,target,w[7]))
            if address in self.callbacks:self.callbacks[address](w)
            return True
        def release(_):
            if self.fail_release:return False
            self.events.append(('capture_release',));return True
        def enable(_,value):
            if self.fail_enable:return False
            self.events.append(('root_enabled',int(value)));return True
        self.services=Services(GEOMETRY(protected(geo)),PROPERTIES(protected(props)),CALLBACK(protected(callback)),RELEASE(protected(release)),ENABLE(protected(enable)))
        self.pointer=DLL.anim_create(c.byref(self.services),None)
        if not self.pointer:raise RuntimeError('Native fixture allocation failed')
        self.storage=DLL.anim_storage(self.pointer).contents
    def __del__(self):
        if self.pointer:DLL.anim_destroy(self.pointer)
    def enqueue(self,w):
        index=I(-77);status=DLL.anim_enqueue(self.pointer,(U*45)(*w),c.byref(index));return status,index.value
    def tick(self):return DLL.anim_tick(self.pointer)
def compare(test,h,n,defined_only=False):
    global CHECKS
    actual=[list(w) for w in n.storage.records];expected=[w.copy() for w in h.model.pool]
    if defined_only:
        for a,b in zip(actual,expected):
            if not a[0] or s(a[6])<=s(a[2]):a[8:12]=b[8:12]=[0]*4
    test.assertIsNone(n.fault);test.assertEqual(actual,expected)
    test.assertEqual(list(n.storage.locks),h.model.locks);test.assertEqual(n.storage.blocked,h.model.blocked)
    test.assertEqual(n.geometry,h.actual_geometry);test.assertEqual(n.events,h.events);CHECKS+=1

class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):compile_host()
    def test_original_sequences(self):
        rng=random.Random(0x105220)
        for i in range(100):
            geometry={0x61000:tuple(rng.randrange(-20000,20000) for _ in range(4)),0x62000:(4,8,5120,448)}
            h=Harness();h.set_geometry(geometry);n=Native(geometry)
            flags=(0,1,2,3,4,7,8,9,11,15)[i%10];delay=i%3;duration=(1,2,6,30)[i%4]
            w=record(0x61000,flags,delay,duration,0,-16,6,336,34);w[42:45]=[START,TICK,END]
            w[17:22]=[0,21,0,23,24];w[22:27]=list(map(u,(0,-127,0,256,55)));w[27:32]=list(map(u,(0,255,0,-37,255)))
            index=h.register(w);self.assertEqual(n.enqueue(w),(0,index));h.check(self);compare(self,h,n)
            for _ in range(delay+duration+3):
                n.events.clear();self.assertEqual(n.tick(),0);h.tick(self);compare(self,h,n)
    def test_captured_tick_target_and_reentrant_tick(self):
        geometry={0x61000:(0,0,100,100),0x62000:(1,2,3,4)}
        h=Harness();h.set_geometry(geometry);n=Native(geometry)
        w=record(0x61000,8,0,0);w[42:45]=[START,TICK,END];reentrant=[]
        h.callbacks[START]=lambda m,a,b:m.store(b,4,0x62000)
        h.model.callbacks[START]=lambda model,r:r.__setitem__(0,0x62000)
        def mutate(r):r[0]=0x62000;reentrant.append(n.tick())
        n.callbacks[START]=mutate;h.register(w);self.assertEqual(n.enqueue(w),(0,0));n.events.clear()
        self.assertEqual(n.tick(),0);h.tick(self);compare(self,h,n);self.assertEqual(reentrant,[8])
    def test_low32_interpolation_overflow(self):
        rng=random.Random(0x1c105220)
        for i in range(64):
            geometry={0x61000:tuple(s(rng.getrandbits(32)) for _ in range(4))}
            h=Harness();h.set_geometry(geometry);n=Native(geometry)
            w=record(0x61000,3,0,3);w[13:17]=[rng.getrandbits(32) for _ in range(4)]
            w[17:22]=[21,22,23,24,25];w[22:32]=[rng.getrandbits(32) for _ in range(10)]
            h.register(w);self.assertEqual(n.enqueue(w),(0,0));h.check(self);compare(self,h,n)
            for _ in range(5):n.events.clear();self.assertEqual(n.tick(),0);h.tick(self);compare(self,h,n)
    def test_partial_preemption_keeps_prior_side_effects(self):
        h=Harness();h.set_geometry({0x61000:(0,0,100,100)});n=Native(h.actual_geometry)
        for priority in (1,-1,0):
            w=record(0x61000,8,0,6,priority);w[44]=END
            slot=h.register(w);self.assertEqual(n.enqueue(w),(0,slot))
        # Both executions begin with the earlier slots already started, so the
        # newcomer can finish one before a later higher-priority slot blocks it.
        for i in (0,1):
            h.m.store(POOL+i*180+24,4,1);h.model.pool[i][6]=1;n.storage.records[i][6]=1
        for _ in range(3):n.events.clear();self.assertEqual(n.tick(),0);h.tick(self);compare(self,h,n)
        self.assertEqual(n.storage.records[0][0],0);self.assertEqual(n.storage.records[2][0],0)
    def test_original_cascade_enqueue_slot_order(self):
        for selected in range(4):
            rows=[0x61000+i*0x100 for i in range(4)];focus=[r+0x1000 for r in rows]
            geometry={r:(256,320,5120,448) for r in rows};h=Harness();h.selected=selected;h.set_geometry(geometry);n=Native(geometry)
            put(h.m,0x10c7510,rows);put(h.m,0x10c7520,focus)
            def row(i):
                w=record(rows[i],11,2,6,0,16,6,336,34)
                if i<3:w[32]=i+1;w[43]=0x136fe0
                else:w[44]=0x137030
                return w
            def model_next(model,w):
                if s(w[7])>2:model.register(row(w[32]));w[43]=0
            def native_next(w):
                if s(w[7])>2:
                    self.assertEqual(n.enqueue(row(w[32]))[0],0);w[43]=0
            native_focus=[0];h.model.focus=0
            h.model.callbacks.update({0x136fe0:model_next,0x137030:lambda model,w:setattr(model,'focus',focus[selected])})
            n.callbacks.update({0x136fe0:native_next,0x137030:lambda w:native_focus.__setitem__(0,focus[selected])})
            h.invoke(0x137070,rows[0],0);h.model.register(row(0));self.assertEqual(n.enqueue(row(0)),(0,0))
            h.check(self,False,True);compare(self,h,n,True)
            for _ in range(29):
                n.events.clear();self.assertEqual(n.tick(),0);h.tick(self,False,True)
                n.events[:]=[e for e in n.events if e[0]!='callback'];compare(self,h,n,True)
                self.assertEqual(native_focus[0],h.m.load(0x1c0920,4));self.assertEqual(native_focus[0],h.model.focus)
    def test_full_pool_rebind_and_invalid_records(self):
        n=Native({0x61000:(0,0,10,10)})
        self.assertEqual(n.enqueue(record(0x61000,8,100,1)),(0,0));before=bytes(n.storage);events=n.events.copy()
        self.assertEqual(DLL.anim_rebind(n.pointer,c.byref(n.services),None),9)
        self.assertEqual(bytes(n.storage),before);self.assertEqual(n.events,events)
        for i in range(1,256):self.assertEqual(n.enqueue(record(0x61000,8,100,1)),(0,i))
        before=bytes(n.storage);self.assertEqual(n.enqueue(record(0x61000,8,100,1)),(4,-77));self.assertEqual(bytes(n.storage),before)
        for w in (record(0),record(0x61000,1,0,0),record(0x61000,0,-1,1),record(0x61000,0,0,-1)):
            self.assertEqual(n.enqueue(w),(3,-77));self.assertEqual(bytes(n.storage),before)
    def test_service_failures_stop_and_retain_evidence(self):
        for kind in ('geometry','properties','callback','release','enable'):
            n=Native({0x61000:(0,0,10,10)});w=record(0x61000,9,0,2);w[43]=TICK
            if kind in ('release','enable'):
                setattr(n,'fail_'+kind,True);self.assertEqual(n.enqueue(w),(7,-77))
            else:
                self.assertEqual(n.enqueue(w),(0,0));setattr(n,'fail_'+kind,True);self.assertEqual(n.tick(),7)
            before=bytes(n.storage);self.assertEqual(n.tick(),7);self.assertEqual(bytes(n.storage),before)
            self.assertEqual(DLL.anim_status(n.pointer),7);self.assertIsNone(n.fault)
    def test_lock_full_invalid_state_and_unblock_failure(self):
        n=Native({0x61000:(0,0,10,10)})
        for i in range(256):n.storage.locks[i]=1
        before=bytes(n.storage);events=n.events.copy()
        self.assertEqual(n.enqueue(record(0x61000,8,0,1)),(5,-77))
        self.assertEqual(bytes(n.storage),before);self.assertEqual(n.events,events)
        # Invalid callback-mutated arithmetic must stop before any division.
        n=Native({0x61000:(0,0,10,10)});w=record(0x61000,1,0,1);w[42]=START
        n.callbacks[START]=lambda r:r.__setitem__(3,0)
        self.assertEqual(n.enqueue(w),(0,0));self.assertEqual(n.tick(),6)
        before=bytes(n.storage);self.assertEqual(n.tick(),6);self.assertEqual(bytes(n.storage),before)
        # A failing final root-enable service keeps the blocked flag as evidence.
        n=Native({0x61000:(0,0,10,10)})
        self.assertEqual(n.enqueue(record(0x61000,8,0,0)),(0,0));n.fail_enable=True
        self.assertEqual(n.tick(),7);self.assertEqual(n.storage.blocked,1)
        self.assertFalse(any(n.storage.locks));self.assertEqual(n.storage.records[0][0],0)
        before=bytes(n.storage);self.assertEqual(n.tick(),7);self.assertEqual(bytes(n.storage),before)
    def test_fade_boundaries_and_record_constructor(self):
        for duration in (1,2,6,30,255):
            for elapsed in range(duration+1):
                screen,shared=I(-7),I(-9)
                self.assertEqual(DLL.anim_fade(elapsed,duration,c.byref(screen),c.byref(shared)),1)
                self.assertEqual((screen.value,shared.value),(128+elapsed*127//duration,elapsed*128//duration))
        for elapsed,duration in ((0,0),(-1,30),(31,30),(0x1000000,0x1000000)):
            screen,shared=I(-7),I(-9);self.assertEqual(DLL.anim_fade(elapsed,duration,c.byref(screen),c.byref(shared)),0)
            self.assertEqual((screen.value,shared.value),(-7,-9))
        for x in (-2147483648,-12345,0,12345,2147483647):
            result=(U*45)();DLL.anim_make(result,0x61000,11,2,6,-1,x,6,336,34)
            self.assertEqual(list(result),record(0x61000,11,2,6,-1,x,6,336,34))

if __name__=='__main__':
    sources={str(p):sha(p) for p in [HERE/'animation.hpp',HERE/'animation.cpp',HERE/'bridge.cpp',Path(__file__)]}
    frozen={str(p):sha(p) for p in CONTRACT.rglob('*') if p.is_file() and '__pycache__' not in str(p)}
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
    unchanged=all(sha(p)==h for p,h in {**sources,**frozen}.items())
    report=dict(status='passed' if result.wasSuccessful() and unchanged else 'failed',tests=result.testsRun,native_state_comparisons=CHECKS,
        original_executed=TOTAL,source_pins=sources,frozen_oracle_files=len(frozen),frozen_oracle_unchanged=unchanged,
        limit='Bounded native scheduler against original-instruction fixtures; no Xbox execution or complete screen timing proof.')
    (HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n');raise SystemExit(not result.wasSuccessful() or not unchanged)
