"""Original instruction execution versus independent bounded scheduler model."""
from pathlib import Path
import itertools,json,random,struct,unittest
from original_integer import Machine,MASK,signed
from source_pin import HERE,RANGES,program,sha
from model import Model,record,u,s,lerp
POOL=0x10af980;LOCKS=0x10bdd50;BLOCKED=0x10bde50;ROOT=0x60000;INPUT=0x40000
START,TICK,END=0x777100,0x777200,0x777300
TOTAL=dict(cases=0,instructions=0,compared_values=0)
WORDS=None
def load_program():
    global WORDS
    if WORDS is None:WORDS=program(RANGES)
    return WORDS
def put(m,address,words):
    for i,w in enumerate(words):m.store(address+4*i,4,w)
def get(m,address,count):return [m.load(address+4*i,4) for i in range(count)]
class Harness:
    def __init__(self):
        self.m=Machine(load_program());self.model=Model();self.events=[];self.callbacks={};self.selected=0
        self.m.zero(POOL,256*180);self.m.zero(LOCKS,0x104);self.m.zero(0x1b6b44,4);self.m.zero(0x1c0920,4)
        self.m.store(0x1b8d2c,4,ROOT);self.m.api=self.api
    def api(self,address):
        m=self.m;a,b,c=[r&0xffffffff for r in m.r[4:7]]
        if address in (0x14cc14,0x14ccc0):
            g=self.actual_geometry[a];pair=g[:2] if address==0x14cc14 else g[2:]
            m.store(b,4,pair[0]);m.store(c,4,pair[1])
        elif address==0x14c93c:
            props=tuple((m.load(b+i*16,4),signed(m.load(b+i*16+8,8),64)) for i in range(c))
            if a==ROOT and props in (((17,0),),((17,1),)):self.events.append(('root_enabled',props[0][1]))
            else:
                self.events.append(('properties',a,props));g=list(self.actual_geometry[a])
                for key,value in props:
                    if key in (9,11,14,16):g[(9,11,14,16).index(key)]=value
                self.actual_geometry[a]=tuple(g)
        elif address==0x152268:self.events.append(('capture_release',))
        elif address==0x14d070:self.events.append(('opacity',a,s(b)))
        elif address==0x13b438:m.r[2]=self.selected
        elif address in (START,TICK,END):
            self.events.append(('callback',address,a,m.load(b+28,4)))
            if address in self.callbacks:self.callbacks[address](m,a,b)
        else:raise AssertionError(('Unmodelled service',hex(address)))
    def set_geometry(self,values):self.actual_geometry=values.copy();self.model.geometry=values.copy()
    def invoke(self,address,*args):
        result=self.m.invoke(address,*args);TOTAL['instructions']+=self.m.steps;return s(result[0])
    def register(self,w):
        put(self.m,INPUT,w);actual=self.invoke(0x104ed8,INPUT);expected=self.model.register(w)
        if actual!=expected:raise AssertionError(('register',actual,expected))
        return actual
    def check(self,test,events=True,defined_only=False):
        actual=[get(self.m,POOL+i*180,45) for i in range(256)]
        expected=[w.copy() for w in self.model.pool]
        if defined_only:
            # Constructor deliberately leaves starting geometry untouched;
            # it is overwritten at start before any interpolation reads it.
            for a,b in zip(actual,expected):
                if not a[0] or s(a[6])<=s(a[2]):a[8:12]=b[8:12]=[0]*4
        test.assertEqual(actual,expected)
        test.assertEqual([self.m.load(LOCKS+i,1) for i in range(256)],self.model.locks)
        test.assertEqual(self.m.load(BLOCKED,4),self.model.blocked)
        test.assertEqual(self.actual_geometry,self.model.geometry)
        if events:test.assertEqual(self.events,self.model.events)
        TOTAL['cases']+=1;TOTAL['compared_values']+=256*45+257+4*len(self.actual_geometry)
    def tick(self,test,events=True,defined_only=False):
        self.events.clear();self.model.events.clear();self.invoke(0x105550);self.invoke(0x11aad8);self.model.tick();self.check(test,events,defined_only)

class Tests(unittest.TestCase):
    def test_secondary_integer_unit_and_unaligned_pairs(self):
        m=Machine({});m.pc=0
        for a,b in itertools.product((-123456,-17,-1,0,1,17,123456),(-17,-1,1,17)):
            m.r[4]=a&MASK;m.r[5]=b&MASK
            m.plain((0x1c<<26)|(4<<21)|(5<<16)|0x1a)
            q=abs(a)//abs(b)*(-1 if (a<0)!=(b<0) else 1)
            self.assertEqual((signed(m.lo1,64),signed(m.hi1,64)),(q,a-q*b))
            m.plain((0x1c<<26)|(6<<11)|0x12);self.assertEqual(signed(m.r[6],64),q)
            m.plain((0x1c<<26)|(4<<21)|(5<<16)|(6<<11)|0x18)
            self.assertEqual(signed(m.r[6],64),signed(a*b,32))
        for offset in range(8):
            m.zero(0x100,32);m.zero(0x200,32)
            data=bytes(range(16))
            for i,v in enumerate(data):m.store(0x100+i,1,v)
            m.r[4]=0x100+offset;m.r[5]=0x200+offset;m.r[6]=0xdeadbeef
            m.plain((0x1a<<26)|(4<<21)|(6<<16)|7);m.plain((0x1b<<26)|(4<<21)|(6<<16))
            self.assertEqual(m.r[6],int.from_bytes(data[offset:offset+8],'little'))
            m.plain((0x2c<<26)|(5<<21)|(6<<16)|7);m.plain((0x2d<<26)|(5<<21)|(6<<16))
            self.assertEqual(bytes(m.load(0x200+i,1) for i in range(32)),bytes(offset)+data[offset:offset+8]+bytes(24-offset))
    def test_delay_inclusive_endpoints_properties_and_callbacks(self):
        rng=random.Random(0x105220)
        for flags,delay,duration in itertools.product((0,1,2,3,4,7,8,9,11,15),(0,1,2),(1,2,6,30)):
            h=Harness();h.set_geometry({0x61000:tuple(rng.randrange(-800,800) for _ in range(4))})
            w=record(0x61000,flags,delay,duration,0,-16,6,336,34);w[42:45]=[START,TICK,END]
            w[17:22]=[0,21,0,23,24];w[22:27]=[0,-127,0,256,55];w[27:32]=[0,255,0,-37,255]
            w=list(map(u,w));h.register(w);h.check(self)
            for _ in range(delay+duration+3):h.tick(self)
            self.assertEqual(h.model.pool[0][0],0)
    def test_original_fade_samples_and_optional_callbacks(self):
        m=Machine(load_program());m.zero(0x10bde84,8);m.zero(INPUT,180);m.zero(0x1bf0a0,4);m.zero(0x63000,32)
        m.store(0x1bf0a0,4,0x63000);events=[]
        for duration in (1,2,6,30,255):
            for elapsed in range(duration+1):
                for callback,aux in ((0,0),(0,1),(END,2),(END,3)):
                    events.clear();m.store(INPUT+12,4,duration);m.store(INPUT+28,4,elapsed)
                    m.store(0x6300c,4,callback);m.store(0x10bde84,4,0x64000 if aux&1 else 0);m.store(0x10bde88,4,0x65000 if aux&2 else 0)
                    def api(a):
                        if a==0x14d070:events.append(('opacity',m.r[4],m.r[5]))
                        elif a==END:events.append(('state',m.r[4]))
                        else:raise AssertionError(hex(a))
                    m.api=api;m.invoke(0x11c7c8,0x61000,INPUT)
                    screen=128+elapsed*127//duration;shared=elapsed*128//duration
                    expected=[('opacity',0x61000,screen)]
                    if callback:expected.append(('state',screen))
                    if aux&1:expected.append(('opacity',0x64000,shared))
                    if aux&2:expected.append(('opacity',0x65000,shared))
                    self.assertEqual(events,expected);TOTAL['cases']+=1;TOTAL['instructions']+=m.steps;TOTAL['compared_values']+=len(expected)
    def test_start_callback_changes_target_before_tick(self):
        h=Harness();h.set_geometry({0x61000:(0,0,100,100),0x62000:(1,2,3,4)})
        w=record(0x61000,8,0,0);w[42:45]=[START,TICK,END]
        h.callbacks[START]=lambda m,a,b:m.store(b,4,0x62000)
        h.model.callbacks[START]=lambda model,r:r.__setitem__(0,0x62000)
        h.register(w);h.tick(self)
        self.assertEqual([e[2] for e in h.events if e[0]=='callback'],[0x61000,0x61000,0x62000])
    def test_preemption_delay_priority_and_end_before_release(self):
        for old_delay,new_priority,old_priority in itertools.product((0,1,4),(-1,0,1),(-1,0,1)):
            h=Harness();h.set_geometry({0x61000:(0,0,100,100)})
            first=record(0x61000,8,old_delay,6,old_priority);first[44]=END
            second=record(0x61000,8,0,2,new_priority);second[42:45]=[START,TICK,END]
            h.register(first);h.register(second);h.check(self)
            for _ in range(12):h.tick(self)
    def test_full_pool_and_input_block_reconciliation(self):
        h=Harness();h.set_geometry({0x61000:(0,0,10,10)})
        for _ in range(256):h.register(record(0x61000,8,100,1))
        self.assertEqual(h.register(record(0x61000,8,100,1)),-1);h.check(self)
        # Source lock release does not unblock immediately; reconciliation does.
        h.events.clear();h.model.events.clear()
        for i in range(256):h.invoke(0x11aab0,i);h.model.locks[i]=0
        self.assertEqual(h.m.load(BLOCKED,4),1)
        h.invoke(0x11aad8);h.model.reconcile();h.check(self)
        h.m.store(LOCKS,1,2);h.model.locks[0]=2;h.events.clear();h.model.events.clear()
        h.invoke(0x11aad8);h.model.reconcile();h.check(self)
    def test_zero_duration_and_global_update_order(self):
        h=Harness();h.set_geometry({0x61000:(0,0,10,10)})
        h.register(record(0x61000,8,0,0));h.tick(self)
        self.assertEqual(h.model.pool[0][0],0)
        h=Harness();h.set_geometry({0x61000:(0,0,10,10)})
        h.register(record(0x61000,1,0,0))
        with self.assertRaisesRegex(AssertionError,'Division|trap'):h.invoke(0x105550)
        with self.assertRaisesRegex(ValueError,'division'):h.model.tick()
        # This routine's original call order places reconciliation after the
        # animation pass, regardless of preceding widget-update services.
        m=Machine(program((0x109dc0,)));calls=[];m.api=lambda address:calls.append(address)
        m.invoke(0x109dc0);self.assertEqual(calls,[0x113ae0,0x10d908,0x1164f0,0x145bb0,0x105550,0x11aad8])
        TOTAL['cases']+=1;TOTAL['instructions']+=m.steps;TOTAL['compared_values']+=6
    def test_original_row_cascade_and_deferred_focus(self):
        traces=[]
        for selected in range(4):
            h=Harness();h.selected=selected;rows=[0x61000+i*0x100 for i in range(4)];focus=[r+0x1000 for r in rows]
            h.set_geometry({r:(16*16,20*16,320*16,28*16) for r in rows})
            put(h.m,0x10c7510,rows);put(h.m,0x10c7520,focus)
            def row(index):
                w=record(rows[index],11,2,6,0,16,6,336,34)
                if index<3:w[32]=index+1;w[43]=0x136fe0
                else:w[44]=0x137030
                return w
            def next_row(model,w):
                if s(w[7])>2:model.register(row(w[32]));w[43]=0
            def deferred(model,w):model.focus=focus[selected]
            h.model.callbacks.update({0x136fe0:next_row,0x137030:deferred});h.model.focus=0
            h.invoke(0x137070,rows[0],0);h.model.register(row(0));h.check(self,False,True)
            trace=[]
            for tick in range(1,30):
                h.tick(self,False,True)
                self.assertEqual(h.m.load(0x1c0920,4),h.model.focus)
                self.assertEqual(h.m.load(0x1b6b44,4),h.model.focus)
                # Ignore internal callback trace entries; compare all visible
                # property/lock side effects in their original order.
                self.assertEqual(h.events,[e for e in h.model.events if e[0]!='callback'])
                trace.append(dict(tick=tick,blocked=h.model.blocked,focus=h.model.focus,
                    rows=[dict(widget=r,y=h.model.geometry[r][1]) for r in rows],
                    active=[dict(slot=i,widget=w[0],delay_clock=w[6],elapsed=w[7]) for i,w in enumerate(h.model.pool) if w[0]]))
            self.assertEqual(h.model.focus,focus[selected]);self.assertEqual(h.model.blocked,0)
            traces.append(dict(selected=selected,trace=trace))
        (HERE/'row_cascade_trace.json').write_text(json.dumps(traces,indent=2)+'\n')

if __name__=='__main__':
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(Tests);result=unittest.TextTestRunner(verbosity=2).run(suite)
    report=dict(status='passed' if result.wasSuccessful() else 'failed',tests=result.testsRun,**TOTAL,
        source_evidence_sha256=sha(HERE/'source_evidence.json'),test_sha256=sha(Path(__file__)),
        model_sha256=sha(HERE/'model.py'),interpreter_sha256=sha(HERE/'original_integer.py'),
        scope='Bounded original animation operations with controlled geometry/property/callback services; no PS2 timing or full initial screen claim.')
    (HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n');raise SystemExit(not result.wasSuccessful())
