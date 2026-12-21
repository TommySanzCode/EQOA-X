"""Original poll and frame sequencing; service values are authored test inputs."""
from pathlib import Path
import csv,itertools,json,struct,unittest,sys
sys.dont_write_bytecode=True
from source import Machine,load,sha,raw,ELF,IDENTITY,MASK
from original import Original,LOCKS,BLOCKED
HERE=Path(__file__).resolve().parent
REPORT=dict(poll_cases=0,poll_original_instructions=0,frame_original_instructions=0)
class Tests(unittest.TestCase):
    def test_poll_original_full_return_values_and_order(self):
        program=load();m=Machine(program);events=[];marker=0x12345678;selected=0x63000;text=0x65000
        data=ELF.read_bytes();name=raw(data,0x4fc748,64).split(b'\0')[0].decode('ascii')
        def api(address):
            a,b,c,d,e,f=[x&0xffffffff for x in m.r[4:10]]
            self.assertEqual(m.load(0x1c1cec,4),marker)
            if address==0x1addf8:
                self.assertEqual(a,0x10ca440);events.append(['provider',a]);m.r[2]=provider&MASK
            elif address==0x13b438:
                self.assertEqual((a,b),(0x4fc748,0xffffffff));events.append(['read',a,b]);m.r[2]=setting&MASK
            elif address==0x13b480:
                self.assertEqual(a,0x4fc748);events.append(['delete',a])
            elif address==0x11b760:
                self.assertEqual(a,0x49);events.append(['text',a]);m.r[2]=text
            elif address==0x114690:
                self.assertEqual((a,b,c,d,e,f),(2,500,250,text,0x137520,selected))
                events.append(['notice',a,b,c,d,e,f])
                self.assertEqual(m.load(0x1b6b30,4),17) # This task writes 1 only after call.
            else:raise AssertionError(hex(address))
        m.api=api
        values=itertools.product([0,1,-1,0x100000000],[-0x80000000,-1,0,2,3,4,0x7fffffff],
                                [0,2,4,6,7,0xffffffff],[0,1,-1,2,0x100000001],[0,1,2])
        representative=[]
        for provider,device,flags,setting,mode in values:
            events.clear()
            for address,value in [(0x1c1cc0,device),(0x1b6104,flags),(0x1b6100,mode),
                                  (0x1c1cec,marker),(0x1b6b44,selected),(0x1b6b30,17)]:m.store(address,4,value)
            result,count=m.invoke(0x137530);self.assertEqual(result,0)
            should_read=provider==0 and device==3 and flags&6==6
            should_notice=should_read and setting==1 and mode&1==0
            expected=['provider']+(['read'] if should_read else [])+(['delete','text','notice'] if should_notice else [])
            self.assertEqual([e[0] for e in events],expected)
            self.assertEqual(m.load(0x1c1cec,4),0xffffffff if provider==0 else marker)
            self.assertEqual(m.load(0x1b6b30,4),1 if should_notice else 17)
            REPORT['poll_cases']+=1;REPORT['poll_original_instructions']+=count
            if device==3 and flags==6 and setting==1 and mode==0:
                representative.append(dict(provider=provider,events=list(events),return_value=result,marker=m.load(0x1c1cec,4)))
        REPORT.update(setting_key_address=0x4fc748,setting_key=name,representative_poll_traces=representative,
            poll_scope='Exact 137530/140218 original instructions; provider, setting store, text and notice calls are explicit controlled boundaries. No network/device success or original notice rendering implemented.')
    def test_original_frame_shared_lock_lag(self):
        p=Original();m=p.m;listing=HERE.parent/'cursor_routing_contract/source/0011bd28.tsv'
        data=ELF.read_bytes();selected={}
        for row in csv.DictReader(listing.read_text().splitlines(),delimiter='\t'):
            address=int(row['address'],16)
            if 0x11be9c<=address<0x11bebc:
                payload=bytes.fromhex(row['bytes']);self.assertEqual(payload,raw(data,address,4))
                selected[address]=struct.unpack('<I',payload)[0]
        self.assertEqual(len(selected),8);m.words.update(selected);m.stops.add(0x11bebc)
        trace=[];old_api=p.api
        def api(address):
            if address in(0x113ae0,0x10d908,0x1164f0,0x145bb0,0x105550,0x10ece0,0x1392b8):
                trace.append([address,m.load(BLOCKED,4),sum(m.load(LOCKS+i,1)==1 for i in range(256))]);return
            old_api(address)
        m.api=api;p.configure(1,result=1);p.operation(0,[1,0,0,0,0,0,0x70000004,0]);p.drain_events()
        p.invoke(0x11be9c);first=list(trace);self.assertEqual(m.load(BLOCKED,4),1)
        self.assertEqual(sum(m.load(LOCKS+i,1) for i in range(256)),0)
        self.assertEqual(first[-2:],[[0x10ece0,1,0],[0x1392b8,1,0]])
        self.assertEqual(p.drain_events()[0][0],0) # Callback; no enable after tasks.
        trace.clear();p.invoke(0x11be9c);self.assertEqual(m.load(BLOCKED,4),0)
        self.assertEqual(trace[-2:],[[0x10ece0,0,0],[0x1392b8,0,0]])
        self.assertEqual([e[:3] for e in p.drain_events()],[[2,1,0]])
        REPORT['frame_original_instructions']=p.instructions
        REPORT['frame_source']=dict(path=str(listing),sha256=sha(listing),addresses=list(selected),
            bytes_sha256=__import__('hashlib').sha256(raw(data,0x11be9c,32)).hexdigest())
        REPORT['frame_traces']=[first,trace]
if __name__=='__main__':
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
    REPORT.update(status='passed' if result.wasSuccessful() else 'failed',tests=result.testsRun,
        source_pins={str(p):sha(p) for p in [Path(__file__),HERE/'source.py',HERE/'original.py',HERE/'source_evidence_v2.json',HERE.parent/'animation_contract/original_integer.py']})
    (HERE/'boundary_verification.json').write_text(json.dumps(REPORT,indent=2)+'\n')
    if not result.wasSuccessful():sys.exit(1)
