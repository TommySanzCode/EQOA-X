"""Differential and ordered-service proofs using pinned original cursor words."""
from pathlib import Path
import itertools,json,random,sys,unittest
sys.dont_write_bytecode=True
from source_pin import HERE,sha
from original import Machine,routing_machine,route,ROOT,VTABLE,WIDGET,WIDGET2,NODE,CURRENT,DEFERRED,PENDING,ELIGIBLE,MODE,TARGET,BLOCKED,CLOCK
import model
TOTAL=dict(cases=0,instructions=0,compared_values=0)
def count(m,values=1):TOTAL['cases']+=1;TOTAL['instructions']+=m.steps;TOTAL['compared_values']+=values
def state(m):return dict(current=m.values(CURRENT,2),target=m.values(TARGET,2),deferred=m.load(DEFERRED,4),pending=m.load(PENDING,4),eligible=m.load(ELIGIBLE,4),mode=m.load(MODE,4),blocked=m.load(BLOCKED,4),idle=m.load(0x1c093c,4),accumulated=m.values(ROOT+0x9c0,4))
def fill(m,**values):
    addresses=dict(current=CURRENT,target=TARGET,deferred=DEFERRED,pending=PENDING,eligible=ELIGIBLE,mode=MODE,blocked=BLOCKED,idle=0x1c093c,accumulated=ROOT+0x9c0)
    for key,value in values.items():
        for i,word in enumerate(value if isinstance(value,(list,tuple))else[value]):m.store(addresses[key]+4*i,4,word)

class CursorTests(unittest.TestCase):
    def test_original_one_frame_orders_input_routing_animation_then_root(self):
        expected=[0x11bf70,0x144cb8,0x11c240,0x148620,0x700080,0x138138,0x13b828,0x116708,0x13b6b8,0x10a188,
            0x113ae0,0x10d908,0x1164f0,0x145bb0,0x105550,0x11aad8,0x1182c0,0x10ece0,0x1392b8,
            *([0x14b1a8]*6),0x10b108,0x14c778,0x1401a8,0x13fb08,0x11bfc0]
        m=Machine((0x11bd28,0x109dc0));m.store(0x1bee60,4,0x700080);m.stops={0x11bf18};calls=[]
        # Established launcher-loop base from the earlier prologue; execute the
        # real loop-entry branch and its s8 initialization delay slot as well.
        m.r[19]=0x10c0000;m.store(0x10bde7c,4,1)
        m.api=lambda address:calls.append(address);m.invoke(0x11be0c)
        self.assertEqual(calls,expected);count(m,len(calls))
    def test_request_center_and_eligibility(self):
        rng=random.Random(0x138708);geometries=[(256,2272+i*704,9728,544)for i in range(4)]
        geometries += [tuple(rng.getrandbits(32)for _ in range(4))for _ in range(200)]
        for geometry,eligible in itertools.product(geometries,(0,1,7)):
            m=routing_machine();fill(m,eligible=eligible,target=[0x12345678,0x87654321],pending=0)
            events=[]
            def api(target):
                self.assertIn(target,(0x700010,0x700020));events.append(target);pair=geometry[:2]if target==0x700010 else geometry[2:]
                m.store(m.r[5],4,pair[0]);m.store(m.r[6],4,pair[1])
            m.api=api;m.invoke(0x138708,WIDGET)
            self.assertEqual(m.values(TARGET,2),model.center(geometry)if eligible else[0x12345678,0x87654321])
            self.assertEqual(m.load(PENDING,4),int(bool(eligible)));self.assertEqual(events,[0x700010,0x700020]if eligible else[]);count(m,5)
    def test_zero_request_is_nearest_search_boundary(self):
        for eligible,found in itertools.product((0,1),(0,1)):
            m=routing_machine();fill(m,eligible=eligible,current=[5120,2544],target=[1,2]);calls=[]
            def api(target):
                self.assertEqual(target,0x106c98);calls.append(tuple(m.r[4:8]));m.store(m.r[8],4,77);m.store(m.r[8]+4,4,88);m.r[2]=found
            m.api=api;m.invoke(0x138708,0)
            self.assertEqual(m.values(TARGET,2),[77,88]if eligible and found else[1,2]);self.assertEqual(m.load(PENDING,4),eligible and found)
            self.assertEqual(len(calls),eligible)
            if eligible:self.assertEqual(calls[0][:3],(5120,2544,4))
            count(m,5)
    def test_full_settled_routing_consume_after_packet(self):
        geometry={WIDGET:(256,2272,9728,544)}
        for blocked,pending,held,mouse in itertools.product((0,1),(0,1),(0,0x20),((0,0,0,0),(2,0,0,-1),(0,0,1,0))):
            m=routing_machine();fill(m,blocked=blocked,pending=pending,current=[5104,2528],target=[5136,2560],deferred=WIDGET,accumulated=[5,6,7,0])
            expected,events=model.route(state(m),held,mouse,geometry);actual_events=route(m,held,mouse,geometry)
            self.assertEqual(state(m),expected);self.assertEqual(actual_events,events);count(m,14)
        # A deferred destination cannot affect the packet already submitted.
        m=routing_machine();fill(m,current=[5000,2400],deferred=WIDGET)
        route(m,geometry=geometry);self.assertEqual(m.values(ROOT+0x9c0,2),[0,0]);self.assertEqual(m.values(TARGET,2),[5120,2544]);count(m,4)
        route(m,geometry=geometry);self.assertEqual(m.values(ROOT+0x9c0,2),[120,144]);self.assertEqual(m.values(CURRENT,2),[5000,2400]);count(m,4)
    def test_threshold_full_word_wrap_and_pending_blocked_buttons(self):
        for dx,dy,blocked,primary in itertools.product((-3,-2,-1,0,1,2,3),( -2,-1,0,1,2),(0,1),(0,1)):
            m=routing_machine();fill(m,blocked=blocked,pending=1,current=[0,0xffffffff],target=[model.u(dx),model.u(0xffffffff+dy)])
            expected,events=model.route(state(m),0x20 if primary else 0,(0,0,0,0),{})
            self.assertEqual(route(m,0x20 if primary else 0),events);self.assertEqual(state(m),expected);count(m,14)
            # Existing travel retains primary in its packet even when blocked.
            self.assertEqual(m.load(ROOT+0x9cc,4),primary)
    def test_pointer_producer_moves_before_press_release_and_zero_delta(self):
        for delta,old,new in itertools.product(((0,0),(1,0),(0,-1),(99999,-99999),(-5120,-2544)),range(8),range(8)):
            m=Machine((0x14f7ac,));m.zero(ROOT,0x2000);m.store(ROOT+0x5ac,4,10240);m.store(ROOT+0x5b0,4,7168)
            m.store(ROOT+0x998,4,5120);m.store(ROOT+0x99c,4,2544);m.store(ROOT+0x9a0,4,old)
            for i,v in enumerate((*delta,0,new)):m.store(ROOT+0x9c0+i*4,4,v)
            events=[]
            def api(target):
                self.assertEqual(m.r[4],ROOT+0x9d0);position=tuple(m.r[i]&0xffffffff for i in(5,6))
                if target==0x1515b0:events.append(('movement',*position))
                elif target==0x1516fc:events.append(('press',m.r[8]&0xffffffff,*position))
                elif target==0x1517e0:events.append(('release',m.r[8]&0xffffffff,*position))
                else:self.fail(hex(target))
            m.api=api;m.invoke(0x14f7ac,ROOT);position,expected=model.pointer([5120,2544],[10240,7168],[model.u(delta[0]),model.u(delta[1]),0,new],old,0)
            self.assertEqual(events,expected);self.assertEqual(m.values(ROOT+0x998,2),position);self.assertEqual(m.values(ROOT+0x9c0,4),[0,0,0,new]);self.assertEqual(m.load(ROOT+0x9a0,4),new);count(m,8+len(events))
    def test_focus_fifo_leave_before_enter_and_finite_capacity(self):
        for old,new,index,existing in itertools.product((0,WIDGET),(0,WIDGET,WIDGET2),(0,99),(0,98,99,100)):
            m=Machine((0x14f0d4,0x151944,0x1519a4,0x151ee8,0x151c9c));m.zero(ROOT,0x2000);q=ROOT+0x9d0
            m.store(q+0xfc8,4,index);m.store(q+0xfcc,4,index);m.store(q+0xfd0,4,existing)
            m.invoke(0x14f0d4,ROOT,old,new)
            expected=([]if old==new else([(15,old)]if old else[])+([(14,new)]if new else[]))[:100-existing]
            self.assertEqual(m.load(q+0xfd0,4),existing+len(expected))
            for i,e in enumerate(expected):
                record=q+((index+i)%100)*40;self.assertEqual((m.load(record,2),m.load(record+0x20,4)),e)
            count(m,2*len(expected)+1)
            if existing==0:
                for event in expected:
                    pointer,_=m.invoke(0x151c9c,q)
                    self.assertEqual((m.load(pointer,2),m.load(pointer+0x20,4)),event);count(m,2)
                pointer,_=m.invoke(0x151c9c,q);self.assertEqual(pointer,0);count(m)
    def test_focus_dispatch_cancels_leave_timer_then_clears_then_callbacks(self):
        units=(0x14f668,0x14f7ac,0x151c9c,0x151524)
        for enabled,timer in itertools.product((0,1),(0,0x69000)):
            m=Machine(units);m.zero(ROOT,0x2000);m.zero(VTABLE,0x200);m.zero(WIDGET,0x1000);m.zero(WIDGET2,0x1000);m.zero(NODE,0x100)
            q=ROOT+0x9d0;m.store(ROOT+0x5f8,4,enabled);m.store(ROOT+0x4c,4,VTABLE);m.store(q+0xfd0,4,2)
            for i,(kind,widget)in enumerate(((15,WIDGET),(14,WIDGET2))):m.store(q+i*40,2,kind);m.store(q+i*40+0x20,4,widget)
            m.store(WIDGET+0xc8,4,timer);m.store(WIDGET+0x57c,4,NODE);m.store(WIDGET2+0x578,4,NODE+32)
            for i in range(2):m.store(NODE+i*32+8,8,91+i);m.store(NODE+i*32+16,4,0x700040+i*16)
            events=[]
            def api(target):
                if target==0x151bd8:events.append(('timers_before_queue',m.r[4]))
                elif target==0x14c648:events.append(('root_disabled',))
                elif target==0x14efd0:events.append(('cancel_leave_timer',m.r[5],m.load(WIDGET+0xc8,4)))
                elif target in(0x700040,0x700050):events.append(('leave'if target==0x700040 else'enter',m.r[4],m.r[5],m.load(WIDGET+0xc8,4)))
                else:self.fail(hex(target))
            m.api=api;m.invoke(0x14f668,ROOT)
            expected=[('timers_before_queue',q)]+([('cancel_leave_timer',timer,timer),('leave',WIDGET,91,0),('enter',WIDGET2,92,0)]if enabled else[('root_disabled',)])
            self.assertEqual(events,expected);self.assertEqual(m.load(q+0xfd0,4),0 if enabled else 2);count(m,3+len(events))
    def test_root_position_published_by_late_original_callback_prefix(self):
        for x,y,offset,margin in itertools.product((0,5120,10239),(0,2544,7167),(-16,0,32),(0,8)):
            m=Machine((0x138830,0x14f28c));m.zero(ROOT,0x2000);m.zero(CURRENT,8);m.zero(0x1c0934,0x40)
            m.store(ROOT+0x998,4,x);m.store(ROOT+0x99c,4,y);m.store(ROOT+0x5a0,4,offset);m.store(ROOT+0x5a4,4,-offset);m.store(ROOT+0x5d4,4,margin)
            m.stops={0x139008,0x1388b8};m.invoke(0x138830,ROOT,ROOT,0)
            self.assertEqual(m.values(CURRENT,2),[model.u(x+offset+margin),model.u(y-offset+margin)]);self.assertEqual(m.load(0x1c0940,4),1);count(m,3)
    def test_root_draw_pass_processes_events_before_position_notification(self):
        for visible in(0,1):
            m=Machine((0x14f3d0,0x151524));m.zero(ROOT,0x2000);m.zero(NODE,32)
            m.store(ROOT+0xa4,4,visible);m.store(ROOT+0x9b0,4,NODE);m.store(NODE+8,8,ROOT);m.store(NODE+16,4,0x700060)
            m.store(ROOT+0x5a0,4,16);m.store(ROOT+0x5a4,4,32);m.store(ROOT+0x5d4,4,8);events=[]
            paint=m.load(0x1c2d7c,4)
            def api(target):
                if target==0x14f5b4:events.append('maintenance')
                elif target==0x14f668:
                    events.append('event_processing');m.store(ROOT+0x998,4,5120);m.store(ROOT+0x99c,4,2544)
                elif target==paint:events.append('root_paint')
                elif target==0x700060:
                    self.assertEqual(tuple(m.r[4:6]),(ROOT,ROOT));events.append(tuple(m.values(m.r[6],3)))
                else:self.fail(hex(target))
            m.api=api;m.invoke(0x14f3d0,ROOT)
            self.assertEqual(events,['maintenance','event_processing']+(['root_paint']if visible else[])+[(4,5144,2584)]);count(m,len(events))
    def test_pointer_capture_ownership_and_release_notification_order(self):
        for existing in(0,WIDGET2):
            m=Machine((0x15216c,0x152268));m.zero(ROOT,0x2000);m.store(ROOT+0x9a8,4,existing);events=[]
            def api(target):
                if target==0x14cfe4:m.r[2]=ROOT
                elif target==0x14b164:m.r[2]=1
                elif target in(0x14b680,0x14b6a4,0x1516ac):events.append((target,m.r[4],m.load(ROOT+0x9a8,4)))
                else:self.fail(hex(target))
            m.api=api;value,_=m.invoke(0x15216c,WIDGET)
            self.assertEqual(value,int(existing==0));self.assertEqual(m.load(ROOT+0x9a8,4),existing or WIDGET)
            self.assertEqual(events,[]if existing else[(0x14b680,WIDGET,WIDGET),(0x1516ac,ROOT+0x9d0,WIDGET)]);count(m,len(events)+2)
            events.clear();value,_=m.invoke(0x152268,WIDGET)
            self.assertEqual(value,1);self.assertEqual(m.load(ROOT+0x9a8,4),0)
            self.assertEqual(events,[(0x14b6a4,existing or WIDGET,existing or WIDGET),(0x1516ac,ROOT+0x9d0,existing or WIDGET)]);count(m,4)
            events.clear();value,_=m.invoke(0x152268,WIDGET);self.assertEqual((value,events),(0,[]));count(m,2)

if __name__=='__main__':
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(CursorTests))
    proof=json.loads((HERE/'source_evidence.json').read_text());pins=dict(proof['inputs'])
    for row in proof['ranges']:pins[row['binary']]=row['sha256'];pins[row['listing']]=row['listing_sha256']
    for path in(HERE/'source_pin.py',HERE/'source_evidence.json',HERE/'original.py',HERE/'model.py',Path(__file__)):pins[str(path)]=sha(path)
    if any(sha(p)!=h for p,h in pins.items()):raise ValueError('Pinned source changed')
    output=dict(status='passed'if result.wasSuccessful()else'failed',tests=result.testsRun,**TOTAL,inputs=pins,emulator_executed=False,
        limits='Original integer cursor/routing/queue slices with controlled geometry, hit-test, dispatch, timer and pad services. Cursor graphic prefix only; no arbitrary free-pointer acceleration or full widget/visual integration equivalence.')
    (HERE/'verification.json').write_text(json.dumps(output,indent=2)+'\n');raise SystemExit(0 if result.wasSuccessful()else 1)
