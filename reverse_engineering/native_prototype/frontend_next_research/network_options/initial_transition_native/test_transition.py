"""Compare integrated native initial motion with original instruction sequences."""
from pathlib import Path
import ctypes as c,hashlib,json,os,random,subprocess,sys,unittest
HERE=Path(__file__).resolve().parent;BASE=HERE.parent;CONTRACT=BASE/'initial_transition_contract'
sys.path.insert(0,str(CONTRACT))
from original import Original,SCREEN,SIDEBAR,LABELS,ROWS,s,u
U=c.c_uint32;I=c.c_int32;P=c.c_void_p;B=c.c_bool
class Ids(c.Structure):_fields_=[('screen',U),('sidebar',U),('labels',U*4),('rows',U*4),('footer',U*2)]
class Storage(c.Structure):_fields_=[('records',(U*45)*256),('locks',c.c_uint8*256),('blocked',U)]
class State(c.Structure):_fields_=[('task',U),('allow',U),('busy',U),('selected',U),('deferred',U)]
RELAY=c.CFUNCTYPE(B,P,U,U,c.POINTER(I),U)
DLL=None;DLL_DIRECTORY=None;COUNTS=dict(cases=0,frames=0,original_instructions=0,compared_words=0)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def compile_host():
    global DLL,DLL_DIRECTORY
    out=HERE/'host';out.mkdir(exist_ok=True);compiler=Path('C:/msys64/mingw64/bin/g++.exe')
    args=[str(compiler),'-std=c++17','-O2','-Wall','-Wextra','-Werror','-shared','-static-libgcc','-static-libstdc++',
        str(HERE/'transition.cpp'),str(HERE/'bridge.cpp'),str(BASE/'animation_native/animation.cpp'),'-o',str(out/'transition.dll')]
    env=dict(os.environ);env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    result=subprocess.run(args,env=env,capture_output=True,text=True);(out/'compile.log').write_text(result.stdout+result.stderr);result.check_returncode()
    DLL_DIRECTORY=os.add_dll_directory(str(compiler.parent));DLL=c.CDLL(str(out/'transition.dll'))
    for name,args,ret in [('transition_create',[RELAY,P,c.POINTER(Ids),U],P),('transition_destroy',[P],None),
        ('transition_begin',[P],U),('transition_tick',[P],U),('transition_storage',[P],c.POINTER(Storage)),
        ('transition_state',[P],c.POINTER(State)),('transition_status',[P],U),('transition_callback',[P,U,U,P],U)]:
        f=getattr(DLL,name);f.argtypes=args;f.restype=ret
class Native:
    def __init__(self,geometry,selected=0,device=-1,flags=0,footer=(0,0)):
        self.geometry=geometry.copy();self.opacity={};self.visible={target:0 for target in geometry};self.events=[]
        self.selected=selected;self.device=device;self.fail_kind=None;self.error=None;self.p=None;self.reenter_kind=None;self.reentered=[];self.reenter_tick_kind=None
        self.relay=RELAY(self.call);self.ids=Ids(SCREEN,SIDEBAR,(U*4)(*LABELS),(U*4)(*ROWS),(U*2)(*footer))
        self.p=DLL.transition_create(self.relay,None,c.byref(self.ids),flags)
        if not self.p:raise RuntimeError('Host binding failed')
        self.storage=DLL.transition_storage(self.p).contents;self.state=DLL.transition_state(self.p).contents
    def __del__(self):
        if self.p:DLL.transition_destroy(self.p)
    def call(self,_,kind,target,v,count):
        try:
            if kind==self.fail_kind:return False
            if kind==self.reenter_tick_kind:
                self.reentered.append(DLL.transition_tick(self.p));return True
            if kind==self.reenter_kind:
                r=(U*45)();self.reentered.append(DLL.transition_callback(self.p,0x104dd8,SCREEN,r))
                return True # Illegal nested dispatch must remain failed anyway.
            if kind==1:
                for i,value in enumerate(self.geometry[target]):v[i]=value
            elif kind==2:
                props=tuple((u(v[i]),v[i+1]) for i in range(0,count,2));self.events.append(('properties',target,props));g=list(self.geometry[target])
                for key,value in props:
                    if key in(9,11,14,16):g[(9,11,14,16).index(key)]=value
                self.geometry[target]=tuple(g)
            elif kind==3:self.events.append(('capture_release',))
            elif kind==4:self.events.append(('root_enabled',v[0]))
            elif kind==5:self.opacity[target]=v[0];self.events.append(('opacity',target,v[0]))
            elif kind==6:
                if self.visible[target]!=1:self.visible[target]=1;self.events.append(('redraw',target))
            elif kind==7:self.events.append(('reset_controls',))
            elif kind==8:self.events.append(('shared_fade',u(v[0]),u(v[1])))
            elif kind==9:v[0]={2:11,3:22}[target];self.events.append(('config',target))
            elif kind==10:self.events.append(('audio_setup',*(u(v[i]) for i in range(4))))
            elif kind==11:v[0]=0x73000;self.events.extend([('task_init',0,0,target,0),('task_register',)])
            elif kind==12:v[0]=self.device;self.events.append(('device_query',))
            elif kind==13:self.events.append(('setting_delete',target))
            elif kind==14:self.events.append(('footer_update',target,0,0))
            elif kind==15:v[0]=s(self.selected);self.events.append(('selection_read',))
            else:raise AssertionError(('Unknown native hook',kind))
            return True
        except BaseException as error:self.error=repr(error);return False
    def begin(self):self.events.clear();return DLL.transition_begin(self.p)
    def tick(self):self.events.clear();return DLL.transition_tick(self.p)
    def snapshot(self):
        records=[]
        for row in self.storage.records:
            w=list(row)
            if not w[0]:w=[0]*45
            elif s(w[6])<=s(w[2]):w[8:12]=[0]*4
            records.append(w)
        return dict(records=records,locks=list(self.storage.locks),blocked=self.storage.blocked,geometry=self.geometry.copy(),
            opacity=self.opacity.copy(),visible=self.visible.copy(),events=self.events.copy(),
            **{name:getattr(self.state,name) for name,_ in State._fields_})
def compare(test,h,n):
    test.assertIsNone(n.error)
    actual=n.snapshot();expected=h.snapshot()
    for key in expected:test.assertEqual(actual[key],expected[key],key)
    COUNTS['frames']+=1;COUNTS['compared_words']+=256*45+257+5
def geometry(seed=0):
    rng=random.Random(seed)
    g={SCREEN:(0,1200,10240,4768),SIDEBAR:(0,1360,2880,416)}
    g.update({label:(rng.randrange(-400,400),rng.randrange(-400,400),5120,448) for label in LABELS});return g
class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):compile_host()
    def test_original_full_initial_transition(self):
        trace=[]
        for case in range(16):
            selected=case%4;device=(-1,0)[case//4%2];flags=(0,2,6,0xffffffff)[case//4]
            footer=((0,0),(0x74000,0),(0,0x75000),(0x74000,0x75000))[case%4]
            g=geometry(case);h=Original(g,selected,device,flags,footer);n=Native(g,selected,device,flags,footer)
            h.begin();self.assertEqual(n.begin(),0);compare(self,h,n);case_trace=[]
            for tick in range(1,65):
                h.tick();self.assertEqual(n.tick(),0);compare(self,h,n)
                case_trace.append(dict(tick=tick,blocked=n.storage.blocked,opacity=n.opacity.get(SCREEN),deferred=n.state.deferred,
                    active=[dict(slot=i,target=w[0],elapsed=w[7],delay_clock=w[6]) for i,w in enumerate(n.storage.records) if w[0]],
                    geometry=n.geometry.copy(),events=n.events.copy()))
            self.assertEqual(n.state.deferred,ROWS[selected]);self.assertEqual(n.storage.blocked,0)
            self.assertEqual(n.state.allow,int(device>=0 or not flags&2))
            self.assertEqual(next(r['tick'] for r in case_trace if r['deferred']),58)
            # Publishing a deferred ID must not call an immediate focus service.
            self.assertEqual(case_trace[57]['events'][-2:],[('selection_read',),('root_enabled',1)])
            COUNTS['cases']+=1;COUNTS['original_instructions']+=h.instructions
            if case<4:trace.append(dict(selected=selected,trace=case_trace))
        (HERE/'host/initial_trace.json').write_text(json.dumps(trace,indent=2)+'\n')
    def test_repeated_start_pool_and_selection_boundaries(self):
        n=Native(geometry());self.assertEqual(n.begin(),0);before=n.snapshot();self.assertEqual(DLL.transition_begin(n.p),4);self.assertEqual(n.snapshot(),before)
        n=Native(geometry());n.storage.records[10][0]=0x12345;before=n.snapshot();self.assertEqual(DLL.transition_begin(n.p),5);self.assertEqual(n.snapshot(),before)
        n=Native(geometry(),selected=4);self.assertEqual(n.begin(),0)
        for _ in range(57):self.assertEqual(n.tick(),0)
        self.assertEqual(n.tick(),9);self.assertEqual(DLL.transition_status(n.p),9);self.assertEqual(n.state.deferred,0)
    def test_external_failures_stop_without_success(self):
        for kind in (5,7,8,9,10,6,11,12,13,14,15):
            n=Native(geometry(),flags=6,footer=(0x74000,0));n.fail_kind=kind
            status=n.begin()
            if status==0:
                for _ in range(64):
                    status=n.tick()
                    if status:break
            self.assertNotEqual(status,0);self.assertIsNone(n.error);self.assertEqual(DLL.transition_status(n.p),7)
            before=n.snapshot();r=(U*45)()
            self.assertEqual(DLL.transition_callback(n.p,0x999,SCREEN,r),0)
            self.assertEqual(DLL.transition_status(n.p),7);self.assertEqual(n.snapshot(),before)
            self.assertEqual(DLL.transition_tick(n.p),7);self.assertEqual(n.snapshot(),before)
        n=Native(geometry());r=(U*45)();self.assertEqual(DLL.transition_callback(n.p,0x999,SCREEN,r),0)
        self.assertEqual(DLL.transition_status(n.p),8)
    def test_device_signed_return_and_flag_crossings(self):
        for device,flags in ((-1,2),(0,6),(-2147483648,0),(-2147483648,2),(-2147483648,6),(2147483647,6)):
            h=Original(geometry(),0,device,flags);n=Native(geometry(),0,device,flags)
            h.begin();self.assertEqual(n.begin(),0);compare(self,h,n)
            for _ in range(34):h.tick();self.assertEqual(n.tick(),0);compare(self,h,n)
            self.assertEqual(n.state.allow,int(device>=0 or not flags&2))
            COUNTS['cases']+=1;COUNTS['original_instructions']+=h.instructions
    def test_reentrant_callback_latches_and_stops(self):
        n=Native(geometry());self.assertEqual(n.tick(),10);self.assertEqual(n.begin(),0);n.reenter_kind=6
        self.assertEqual(n.tick(),0);self.assertEqual(n.tick(),0);self.assertEqual(n.tick(),8)
        self.assertEqual(n.reentered,[0]);self.assertEqual(DLL.transition_status(n.p),8)
        before=n.snapshot();self.assertEqual(DLL.transition_tick(n.p),8);self.assertEqual(n.snapshot(),before)
    def test_reentrant_tick_during_begin_and_update(self):
        for kind in (5,7,9):
            n=Native(geometry());n.reenter_tick_kind=kind
            self.assertEqual(n.begin(),11);self.assertEqual(n.reentered,[11]);self.assertIsNone(n.error)
            self.assertTrue(all(not w[6] and not w[7] for w in n.storage.records))
            before=n.snapshot();self.assertEqual(DLL.transition_tick(n.p),11);self.assertEqual(n.snapshot(),before)
        n=Native(geometry());self.assertEqual(n.begin(),0);n.reenter_tick_kind=2
        self.assertEqual(n.tick(),11);self.assertTrue(n.reentered);self.assertEqual(set(n.reentered),{11});self.assertIsNone(n.error)
        before=n.snapshot();self.assertEqual(DLL.transition_tick(n.p),11);self.assertEqual(n.snapshot(),before)
if __name__=='__main__':
    frozen={str(p):sha(p) for name in('animation_contract','animation_native','initial_input_contract','initial_screen') for p in(BASE/name).rglob('*')
        if p.is_file() and '__pycache__' not in p.parts}
    own={str(p):sha(p) for p in list(HERE.glob('*.cpp'))+list(HERE.glob('*.hpp'))+list(HERE.glob('*.py'))+list(CONTRACT.glob('*.py'))}
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
    unchanged=all(sha(p)==h for p,h in {**frozen,**own}.items())
    report=dict(status='passed' if result.wasSuccessful() and unchanged else 'failed',tests=result.testsRun,**COUNTS,
        frozen_files=len(frozen),frozen_unchanged=unchanged,source_pins=own,
        scope='Initial state0 transition5 with original scheduler and controlled platform/widget services; no PS2 frame timing or complete UI claim.')
    (HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n');raise SystemExit(not result.wasSuccessful() or not unchanged)
