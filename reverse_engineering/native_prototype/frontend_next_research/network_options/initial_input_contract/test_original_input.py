"""Execute pinned original words against independent bounded input contracts."""
import itertools,json,random,struct,unittest
from pathlib import Path
from source_pin import HERE,GP,DATA,original,program,raw,sha
from original_integer import Machine,MASK,signed
from input_contract import BITS,sample,provider,pointer_edges,focus_queue,navigation
CURRENT=0x1bf060;PREVIOUS=0x1bf064;REPEAT=0x1bf068;COUNTERS=0x1bf078
CALLBACK=0x10bde80;PAD=0x10af280;OUTPUT=0x40000;WIDGET=0x50000;VTABLE=0x53000
TOTAL={'cases':0,'instructions':0,'compared_values':0}
def count(m,values=1):
    TOTAL['cases']+=1;TOTAL['instructions']+=m.steps;TOTAL['compared_values']+=values
def machine(*addresses):
    m=Machine(program(addresses));data=original()
    for address,size in DATA.items():
        payload=raw(data,address,size)
        for i,v in enumerate(payload):m.store(address+i,1,v)
    return m

class OriginalInputTests(unittest.TestCase):
    def test_sampler_threshold_priority_release_and_overflow(self):
        m=machine(0x11c240);m.zero(CURRENT,0x40);rng=random.Random(0x11c240)
        samples=[]
        for mask in range(32):
            supplied=sum(bit for i,bit in enumerate(BITS) if mask&(1<<i))
            for counter in(0,18,19,20,21,0x7fffffff,0xfffffffe,0xffffffff):
                samples.append((supplied,[counter]*5))
        samples +=[(rng.getrandbits(32),[rng.choice((0,18,19,20,0xffffffff,rng.getrandbits(32)))for _ in BITS]) for _ in range(2048)]
        for supplied,counters in samples:
            old=rng.getrandbits(32);m.store(CURRENT,4,old);m.store(PREVIOUS,4,0x77777777)
            m.store(CALLBACK,4,0x777000)
            for i,v in enumerate(counters):m.store(COUNTERS+i*4,4,v)
            def api(t):
                self.assertEqual(t,0x777000);self.assertEqual(m.r[4],CURRENT)
                m.store(m.r[4],4,supplied);m.r[2]=0x12345678 # Return value is not the pad state.
            m.api=api;m.invoke(0x11c240)
            expected=sample(old,0,counters,supplied)
            got=(m.load(CURRENT,4),m.load(PREVIOUS,4),[m.load(COUNTERS+i*4,4)for i in range(5)],m.load(REPEAT,4))
            self.assertEqual(got,expected);count(m,8)
        m.store(CALLBACK,4,0);m.store(CURRENT,4,0xffffffff)
        m.invoke(0x11c240)
        self.assertEqual([m.load(CURRENT+i*4,4)for i in range(3)],[0,0xffffffff,0]);count(m,3)

    def test_configuration_latch_and_merged_auxiliary(self):
        m=machine(0x11c1e8,0x11c410,0x11c438,0x11c460,0x148620,0x148658,0x148668)
        m.zero(CURRENT,0x30);m.zero(0x1c1d5c,8)
        for old_flag,polarity in itertools.product((0,1,7),(0,1,8,0xffffffff)):
            m.store(0x1b6b3c,4,old_flag);m.invoke(0x11c1e8,0x101010,polarity)
            self.assertEqual(m.load(CALLBACK,4),0x101010)
            self.assertEqual([m.load(0x1bf06c+i*4,4)for i in range(2)], [0x40,0x20]if polarity else[0x20,0x40])
            self.assertEqual(m.load(0x1b6b3c,4),1 if polarity else old_flag);count(m,4)
        for a,b in itertools.product((0,0x20,0x1000,0x87654321),(0,0x40,0x8000,0xffffffff)):
            m.store(CURRENT,4,a);m.store(PREVIOUS,4,b);m.store(0x1c1d5c,4,b);m.store(0x1c1d60,4,a)
            self.assertEqual(m.invoke(0x11c410)[0]&0xffffffff,a|b);count(m)
            self.assertEqual(m.invoke(0x11c438)[0]&0xffffffff,a|b);count(m)
            m.invoke(0x148620);self.assertEqual([m.load(0x1c1d5c+i*4,4)for i in range(2)],[0,b]);count(m,2)

    def test_provider_current_lane_and_suppression(self):
        m=machine(0x101010);m.zero(OUTPUT,4);rng=random.Random(0x101010)
        for active,latch in itertools.product((0,1),(0,1,7)):
            for held in(0,1,0x10,0x20,0x40,0xf000,0xffff):
                packed=(rng.getrandbits(32)<<32)|(held<<16)|rng.getrandbits(16);calls=[]
                m.store(GP-0x7f34,4,latch)
                def api(t):
                    calls.append((t,m.r[4]))
                    if t==0x104240:self.assertEqual(m.r[4],0);m.r[2]=packed
                    elif t==0x183950:m.r[2]=active
                    elif t==0x1839d0:self.assertEqual(m.r[4],packed)
                    else:self.fail(hex(t))
                m.api=api;m.invoke(0x101010,OUTPUT);expected=provider(packed,active,latch)
                self.assertEqual(m.load(OUTPUT,4),expected[0]);self.assertEqual(m.load(GP-0x7f34,4),expected[1] if active or latch else latch)
                self.assertEqual(any(t==0x1839d0 for t,_ in calls),expected[2]);count(m,3)

    def test_raw_report_current_pressed_released_lanes(self):
        m=machine(0x104240);m.zero(PAD,0x98);m.zero(0x503880,8);rng=random.Random(0x104240)
        for state,status,mode in itertools.product((0,1,2,5,6,99),(0,1),(0x41,0x73,0x79)):
            for _ in range(12):
                old,held=rng.getrandbits(16),rng.getrandbits(16)
                m.zero(PAD,0x98);m.store(PAD,2,old);m.store(0x503880,8,10)
                calls=[]
                def api(t):
                    calls.append(t)
                    if t==0x18fa88:self.assertEqual((m.r[4],m.r[5]),(0,0));m.r[2]=state
                    elif t==0x18fa08:
                        self.assertEqual((m.r[4],m.r[5],m.r[6]),(0,0,PAD+0x70))
                        report=bytes((status,mode,((~held)>>8)&255,(~held)&255))
                        for i,v in enumerate(report):m.store(m.r[6]+i,1,v)
                        m.r[2]=4
                    else:self.fail(hex(t))
                m.api=api;packed,_=m.invoke(0x104240,0)
                current=held if state in(2,6)and status==0 and mode in(0x41,0x73)else 0
                self.assertEqual((packed>>16)&65535,current)
                self.assertEqual((packed>>32)&65535,current&~old&65535)
                self.assertEqual((packed>>48)&65535,old&~current&65535)
                self.assertEqual(0x18fa08 in calls,state in(2,6));count(m,4)

    def test_pointer_producer_edges_and_focus_queue(self):
        m=machine(0x14f7ac);m.zero(WIDGET,0x1a00)
        for previous,current in itertools.product(range(8),repeat=2):
            m.store(WIDGET+0x9a0,4,previous);m.store(WIDGET+0x9cc,4,current);events=[]
            def api(t):
                self.assertIn(t,(0x1516fc,0x1517e0));events.append((t,m.r[8]))
            m.api=api;m.invoke(0x14f7ac,WIDGET);press,release=pointer_edges(previous,current)
            self.assertEqual(events,([(0x1516fc,press)]if press else[])+([(0x1517e0,release)]if release else[]))
            self.assertEqual(m.load(WIDGET+0x9a0,4),current);count(m,3)
        m=machine(0x14f0d4)
        for previous,current in itertools.product((0,0x50000,0x51000),repeat=2):
            calls=[]
            def api(t):
                self.assertIn(t,(0x151944,0x1519a4));self.assertEqual(m.r[4],WIDGET+0x9d0)
                calls.append((14 if t==0x151944 else 15,m.r[5]))
            m.api=api;m.invoke(0x14f0d4,WIDGET,previous,current)
            self.assertEqual(calls,focus_queue(previous,current));count(m,len(calls)+1)

    def test_release_inside_only_activation(self):
        m=machine(0x14e434);m.zero(WIDGET,0xa30);m.zero(VTABLE,0x150);m.zero(OUTPUT,0x40)
        m.store(WIDGET+0x4c,4,VTABLE);m.store(VTABLE+0xd8,4,0x770000)
        m.store(WIDGET+0x59c,4,0x771000)
        for event,inside,registered in itertools.product((5,8,9,10),(0,1),(0,1)):
            m.store(OUTPUT,2,event);m.store(OUTPUT+0x14,4,320);m.store(OUTPUT+0x18,4,160)
            m.store(WIDGET+0x59c,4,0x771000 if registered else 0);calls=[]
            def api(t):
                if t==0x14cfe4:m.r[2]=0x54000
                elif t==0x14efd0:pass
                elif t==0x14ef48:m.r[2]=0
                elif t==0x770000:m.r[2]=inside
                elif t==0x151524:
                    self.assertEqual(m.r[4],0x771000);self.assertEqual(m.load(m.r[6],4),12);calls.append(t)
                else:self.fail(hex(t))
            m.api=api;m.invoke(0x14e434,WIDGET,OUTPUT,0,0)
            self.assertEqual(len(calls),int(event in(8,9,10)and bool(inside)and bool(registered)));count(m)

    def test_initial_mode3_and_visibility_animation_records(self):
        m=machine(0x11d768);m.zero(0x1bf090,0x420);m.store(0x1bf090,4,25)
        m.store(0x1bf094,4,0xffffffff);m.store(0x1bf098,4,0xffffffff);m.store(0x1bf0a0,4,0x1c0888)
        calls=[]
        def api(t):
            self.assertIn(t,(0x106b40,0x10a348,0x115360,0x10d4c0,0x145360,0x137108,0x137358,0x1374d0))
            calls.append((t,m.r[4],m.r[5]))
        m.api=api;m.invoke(0x11d768,3,0)
        self.assertEqual(m.load(0x1bf094,4),0)
        self.assertEqual([x[0]for x in calls], [0x106b40,0x10a348,0x115360,0x10d4c0,0x145360,0x137108,0x137358,0x1374d0])
        self.assertEqual(next(x[1]for x in calls if x[0]==0x137108),5);count(m,10)
        m=machine(0x11cc38,0x104df0);m.zero(0x10bde84,0x20);m.zero(0x1b6b44,4);records=[];alpha=[]
        def api(t):
            if t==0x104ed8:
                records.append([m.load(m.r[4]+i*4,4)for i in range(45)]);m.r[2]=0
            elif t==0x14d070:alpha.append((m.r[4],m.r[5]))
            else:self.fail(hex(t))
        m.api=api;m.invoke(0x11cc38,WIDGET,5,0)
        self.assertEqual(len(records),2);self.assertEqual(records[0][:5],[WIDGET,9,0,1,0])
        self.assertEqual(records[0][13:15],[0,75*16]);self.assertEqual(records[1][:5],[WIDGET,8,2,30,0])
        self.assertEqual(records[1][42:45],[0x104dd8,0x11c7c8,0x11c788])
        self.assertEqual(alpha,[(WIDGET,0)]);count(m,17)
        m=machine(0x137320,0x14cf88,0x14cfb8);m.zero(WIDGET,0x110);m.store(0x10c7508,4,WIDGET)
        for old,show in itertools.product((0,1),(0,1,7)):
            m.store(WIDGET+0xa4,4,old);calls=[]
            m.api=lambda t:calls.append(t);m.invoke(0x137320,show)
            self.assertEqual(m.load(WIDGET+0xa4,4),int(bool(show)))
            self.assertEqual(calls,[0x152360]if old!=bool(show)else[]);count(m,2)

    def test_row_cascade_threshold_and_saved_initial_focus(self):
        m=machine(0x137070,0x104df0,0x136fe0,0x137030,0x1386d8)
        for i in range(4):m.store(0x10c7510+i*4,4,WIDGET+i*0x100);m.store(0x10c7520+i*4,4,WIDGET+0x1000+i*0x100)
        m.zero(OUTPUT,0xb4);records=[]
        def api(t):
            if t==0x104ed8:records.append([m.load(m.r[4]+i*4,4)for i in range(45)]);m.r[2]=0
            elif t==0x13b438:self.assertEqual((m.r[4],m.r[5]),(0x4fc6e0,0));m.r[2]=selected
            else:self.fail(hex(t))
        m.api=api
        for i in range(4):
            records.clear();m.invoke(0x137070,WIDGET+i*0x100,i);record=records[0]
            self.assertEqual(record[:5],[WIDGET+i*0x100,11,2,6,0]);self.assertEqual(record[13:15],[256,96])
            self.assertEqual(record[43:45],[0x136fe0,0]if i<3 else[0,0x137030]);count(m,9)
        for elapsed in(0,1,2,3,4,6):
            records.clear();m.store(OUTPUT+0x1c,4,elapsed);m.store(OUTPUT+0x80,4,1);m.store(OUTPUT+0xac,4,0x136fe0)
            m.invoke(0x136fe0,WIDGET,OUTPUT)
            self.assertEqual(len(records),int(elapsed>2));self.assertEqual(m.load(OUTPUT+0xac,4),0 if elapsed>2 else 0x136fe0);count(m,2)
        for selected in range(4):
            m.invoke(0x137030)
            expected=WIDGET+0x1000+selected*0x100
            self.assertEqual(m.load(0x1b6b44,4),expected);self.assertEqual(m.load(0x1c0920,4),expected);count(m,2)

    def test_actual_navigation_gate_and_direction_priority(self):
        # Enter the original integer basic block after the cursor-speed math;
        # stop before pointer movement. Geometry scoring is an explicit service.
        m=machine(0x138138);m.stops={0x138414};m.store(0x1b8d30,4,320);m.store(0x1b8d34,4,160);m.zero(0x80000,8)
        for mask,oldmask,repeat,mode,blocked in itertools.product(range(32),range(16),(0,0x20,0x1000,0x4000),(0,1),(0,1)):
            current=sum(bit for i,bit in enumerate((0x1000,0x2000,0x4000,0x8000,0x20))if mask&(1<<i))
            previous=oldmask<<12;seen=[];m.r[18]=1
            def api(t):
                if t==0x116730:m.r[2]=mode
                elif t==0x11aac8:m.r[2]=blocked
                elif t==0x11c410:m.r[2]=current
                elif t==0x11c438:m.r[2]=previous
                elif t==0x11c460:m.r[2]=repeat
                elif t==0x106c98:
                    self.assertEqual((m.r[4],m.r[5],m.r[7]),(320,160,1));seen.append(m.r[6]);m.r[2]=0
                else:self.fail(hex(t))
            m.api=api;m.invoke(0x13831c)
            expected=navigation(current,previous,repeat,mode,blocked)
            self.assertEqual(seen,[]if expected is None else[expected]);count(m)

def main():
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(OriginalInputTests)
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    proof=dict(schema=1,status='passed'if result.wasSuccessful()else'failed',tests=result.testsRun,**TOTAL,
        mismatches=len(result.failures)+len(result.errors),inputs={p.name:sha(p.read_bytes())for p in[Path(__file__),HERE/'source_pin.py',HERE/'source_evidence.json',HERE/'original_integer.py',HERE/'input_contract.py']},
        limits='Original integer slices with controlled pad reports and explicit service/callback boundaries. No xemu, PS2 runtime, GPU, full widget engine, numeric navigation scoring or whole-screen parity validation.')
    (HERE/'verification.json').write_text(json.dumps(proof,indent=2)+'\n')
    if not result.wasSuccessful():raise SystemExit(1)
if __name__=='__main__':main()
