"""Native differential checks against frozen original NTGUI instruction words.

The stream bridge is host-only. Original external I/O, hit-test and navigation
services are explicit fixtures. No Xbox or complete NTGUI frame is executed.
"""
from pathlib import Path
import hashlib, itertools, json, os, random, subprocess, sys, unittest
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
FROZEN = HERE.parent / 'initial_input_contract'
sys.path.insert(0, str(FROZEN))
from source_pin import GP, DATA, original, program, raw
from original_integer import Machine

CURRENT=0x1bf060; PREVIOUS=0x1bf064; REPEAT=0x1bf068; COUNTERS=0x1bf078
CALLBACK=0x10bde80; PAD=0x10af280; OUTPUT=0x40000; WIDGET=0x50000; VTABLE=0x53000
BITS=(0x1000,0x4000,0x8000,0x2000,0x20)
TOTAL={'original_cases':0,'original_instructions':0,'native_cases':0,'compared_values':0}
SOURCES=[HERE/'input.hpp',HERE/'input.cpp',HERE/'host_driver.cpp',Path(__file__),
         FROZEN/'source_pin.py',FROZEN/'original_integer.py',FROZEN/'source_evidence.json',
         FROZEN/'test_original_input.py',FROZEN/'input_contract.py']
SOURCES+=sorted((FROZEN/'source_v2').glob('*'))
FROZEN_PINS={
    'source_pin.py':'da44b0b43a29e5712f42ef86090dd849597bb241ac457bea78aba07795c47f68',
    'source_evidence.json':'9227f4f42ca4a9c60c1d5cdcae95705210566667c1a2ea07a0a3ef16727ccff9',
    'original_integer.py':'69bce9e4ba66dcf6767ffda28081669850403656e6450a4ed5768b79f767f0e6',
    'test_original_input.py':'7383c0bf4ec92dffefcd09feae0396bd058d1cd5e37b9cfd2f58289478b7c944',
    'input_contract.py':'8dfdd5e9a1448d0e0976b1b1803f59b15ab39b1bd560a0ac4decdeed9103d6a5',
}
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def pins(): return {str(p):sha(p) for p in SOURCES if p.is_file()}
def machine(*addresses):
    m=Machine(program(addresses)); data=original()
    for address,size in DATA.items():
        for i,v in enumerate(raw(data,address,size)): m.store(address+i,1,v)
    return m
def counted(m):
    TOTAL['original_cases']+=1; TOTAL['original_instructions']+=m.steps
def command(kind,*args): return kind+' '+' '.join(str(int(v)) for v in args)

class DifferentialTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        for name,digest in FROZEN_PINS.items():
            if sha(FROZEN/name)!=digest:raise RuntimeError('Frozen oracle identity differs: '+name)
        cls.before=pins(); (HERE/'host').mkdir(exist_ok=True)
        cls.env=dict(os.environ); cls.env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+cls.env.get('PATH','')
        cls.exe=HERE/'host/input_driver.exe'
        args=['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror',
              '-fno-exceptions','-fno-rtti',str(HERE/'input.cpp'),str(HERE/'host_driver.cpp'),'-o',str(cls.exe)]
        p=subprocess.run(args,env=cls.env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=60)
        (HERE/'host/compile.log').write_text(p.stdout); p.check_returncode()
        cls.build_command=args
    @classmethod
    def tearDownClass(cls):
        if cls.before != pins(): raise AssertionError('A source or frozen oracle changed during tests')
    def compare(self,commands,expected):
        p=subprocess.run([str(self.exe)],input='\n'.join(commands)+'\n',text=True,env=self.env,
                         stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=20)
        self.assertEqual(p.returncode,0,p.stderr)
        actual=[json.loads(line) for line in p.stdout.splitlines()]
        self.assertEqual(len(actual),len(expected))
        for i,(a,e) in enumerate(zip(actual,expected)):
            self.assertEqual(a,e,f'case {i}: {commands[i]}')
            TOTAL['compared_values']+=len(e)
        TOTAL['native_cases']+=len(actual)

    def test_sampler_original_threshold_priority_overflow_and_null(self):
        m=machine(0x11c240);m.zero(CURRENT,0x40);rng=random.Random(0x71c240)
        fixtures=[]
        for mask,counter in itertools.product(range(32),(0,18,19,20,21,0x7fffffff,0xfffffffe,0xffffffff)):
            fixtures.append((sum(bit for i,bit in enumerate(BITS) if mask&(1<<i)),[counter]*5))
        fixtures += [(rng.getrandbits(32),[rng.choice((0,18,19,20,0xffffffff,rng.getrandbits(32)))for _ in BITS])for _ in range(2048)]
        cmds=[];expected=[]
        for supplied,counters in fixtures:
            old=rng.getrandbits(32); m.store(CURRENT,4,old);m.store(CALLBACK,4,0x777000)
            for i,v in enumerate(counters):m.store(COUNTERS+i*4,4,v)
            def api(t):
                self.assertEqual((t,m.r[4]),(0x777000,CURRENT));m.store(CURRENT,4,supplied);m.r[2]=0x12345678
            m.api=api;m.invoke(0x11c240);counted(m)
            cmds.append(command('S',old,supplied,*counters))
            expected.append([m.load(a,4)for a in(CURRENT,PREVIOUS,REPEAT)]+[m.load(COUNTERS+i*4,4)for i in range(5)])
        # Actual null callback is distinct from a callback that writes zero.
        m.store(CALLBACK,4,0);m.store(CURRENT,4,0xffffffff)
        before=[m.load(COUNTERS+i*4,4)for i in range(5)]
        m.invoke(0x11c240);counted(m)
        cmds.append(command('S',0xffffffff,0,*before))
        expected.append([m.load(a,4)for a in(CURRENT,PREVIOUS,REPEAT)]+[m.load(COUNTERS+i*4,4)for i in range(5)])
        self.compare(cmds,expected)

    def test_consecutive_samples_repeat_each_sample_then_release(self):
        m=machine(0x11c240);m.zero(CURRENT,0x40);m.store(CALLBACK,4,0x777000)
        cmds=[];expected=[]
        for held in [0x1000]*24+[0,0x4000,0x2000]+[0x20]*21+[0]:
            old=m.load(CURRENT,4); before=[m.load(COUNTERS+i*4,4)for i in range(5)]
            def api(t):self.assertEqual(t,0x777000);m.store(CURRENT,4,held)
            m.api=api;m.invoke(0x11c240);counted(m)
            cmds.append(command('S',old,held,*before))
            expected.append([m.load(a,4)for a in(CURRENT,PREVIOUS,REPEAT)]+[m.load(COUNTERS+i*4,4)for i in range(5)])
        self.assertEqual([row[2]for row in expected[:24]],[0]*19+[0x1000]*5)
        self.compare(cmds,expected)

    def test_config_and_auxiliary_original(self):
        m=machine(0x11c1e8,0x148620);m.zero(CURRENT,0x30);m.zero(0x1c1d5c,8)
        cmds=[];expected=[]
        for old,polarity in itertools.product((0,1,7,0xffffffff),(0,1,8,0xffffffff)):
            m.store(0x1b6b3c,4,old);m.invoke(0x11c1e8,0x101010,polarity);counted(m)
            cmds.append(command('C',old,polarity));expected.append([m.load(0x1bf06c,4),m.load(0x1bf070,4),m.load(0x1b6b3c,4)])
        for now,prev in itertools.product((0,0x20,0x1000,0xffffffff),repeat=2):
            m.store(0x1c1d5c,4,now);m.store(0x1c1d60,4,prev);m.invoke(0x148620);counted(m)
            cmds.append(command('A',now,prev));expected.append([m.load(0x1c1d5c,4),m.load(0x1c1d60,4)])
        self.compare(cmds,expected)

    def test_packed_provider_original_latch_and_discarded_lanes(self):
        m=machine(0x101010);m.zero(OUTPUT,4);rng=random.Random(0x7101010);cmds=[];expected=[]
        for active,latch,held in itertools.product((0,1),(0,1,7,0xffffffff),(0,1,0x10,0x20,0x40,0xf000,0xffff)):
            packed=(rng.getrandbits(32)<<32)|(held<<16)|rng.getrandbits(16);calls=[]
            m.store(GP-0x7f34,4,latch)
            def api(t):
                if t==0x104240:self.assertEqual(m.r[4],0);m.r[2]=packed
                elif t==0x183950:m.r[2]=active
                elif t==0x1839d0:self.assertEqual(m.r[4],packed);calls.append(t)
                else:self.fail(hex(t))
            m.api=api;m.invoke(0x101010,OUTPUT);counted(m)
            cmds.append(command('P',packed,active,latch));expected.append([m.load(OUTPUT,4),m.load(GP-0x7f34,4),len(calls)])
        self.compare(cmds,expected)

    def test_original_raw_report_acceptance_and_endianness(self):
        m=machine(0x104240);rng=random.Random(0x7104240);cmds=[];expected=[]
        for state,status,mode in itertools.product((0,1,2,5,6,99),(0,1,255),(0x41,0x73,0x79)):
            for held in (0,0x20,0x40,0x10,0xf000,0xffff,rng.getrandbits(16)):
                m.zero(PAD,0x98);m.zero(0x503880,8);m.store(PAD,2,rng.getrandbits(16));m.store(0x503880,8,10);calls=[]
                b2,b3=((~held)>>8)&255,(~held)&255
                def api(t):
                    if t==0x18fa88:m.r[2]=state
                    elif t==0x18fa08:
                        self.assertEqual((m.r[4],m.r[5],m.r[6]),(0,0,PAD+0x70));calls.append(t)
                        for i,v in enumerate((status,mode,b2,b3)):m.store(m.r[6]+i,1,v)
                        m.r[2]=4
                    else:self.fail(hex(t))
                m.api=api;packed,_=m.invoke(0x104240,0);counted(m)
                cmds.append(command('R',state,status,mode,b2,b3));expected.append([int(bool(calls)),(packed>>16)&65535])
        self.compare(cmds,expected)

    def test_original_direction_requests_all_gates_and_priorities(self):
        m=machine(0x138138);m.stops={0x138414};m.store(0x1b8d30,4,320);m.store(0x1b8d34,4,160);m.zero(0x80000,8)
        cmds=[];expected=[]
        for mask,previous_mask,repeat,mode,blocked in itertools.product(range(32),range(16),(0,0x20,0x1000,0x4000),(0,1),(0,1)):
            current=sum(bit for i,bit in enumerate(BITS)if mask&(1<<i));previous=sum(bit for i,bit in enumerate(BITS[:4])if previous_mask&(1<<i));calls=[]
            def api(t):
                if t==0x116730:m.r[2]=mode
                elif t==0x11aac8:m.r[2]=blocked
                elif t==0x11c410:m.r[2]=current
                elif t==0x11c438:m.r[2]=previous
                elif t==0x11c460:m.r[2]=repeat
                elif t==0x106c98:
                    self.assertEqual((m.r[4],m.r[5],m.r[7]),(320,160,1));calls.append(m.r[6]);m.r[2]=0
                else:self.fail(hex(t))
            m.api=api;m.r[18]=1;m.invoke(0x13831c);counted(m)
            expected.append([current,previous,repeat,current&0xf000,int(bool(current&0x40)),int(bool(current&0x20)),0,
                             int(bool(current&0x40)and not previous&0x40),int(bool(previous&0x40)and not current&0x40),0,
                             int(bool(current&0x40)),calls[0]if calls else -1])
            cmds.append(command('O',current,previous,repeat,0,0,0x40,0x20,mode,blocked))
        self.compare(cmds,expected)

    def test_original_merge_and_held_edge_observations(self):
        m=machine(0x11c410,0x11c438,0x148658,0x148668);m.zero(CURRENT,0x30);m.zero(0x1c1d5c,8);cmds=[];expected=[]
        for raw_now,raw_prev,aux_now,aux_prev,primary in itertools.product((0,0x10,0x20,0x40),repeat=5):
            if primary not in(0x20,0x40):continue
            m.store(CURRENT,4,raw_now);m.store(PREVIOUS,4,raw_prev);m.store(0x1c1d5c,4,aux_now);m.store(0x1c1d60,4,aux_prev)
            current=m.invoke(0x11c410)[0]&0xffffffff;counted(m)
            previous=m.invoke(0x11c438)[0]&0xffffffff;counted(m)
            secondary=primary^0x60;now=bool(current&primary);old=bool(previous&primary)
            cmds.append(command('O',raw_now,raw_prev,0,aux_now,aux_prev,primary,secondary,1,0))
            expected.append([current,previous,0,0,int(now),int(bool(current&secondary)),int(bool(current&0x10)),
                             int(now and not old),int(old and not now),int(bool(current&0x10)and not previous&0x10),int(now),-1])
        self.compare(cmds,expected)

    def test_original_pointer_edge_producer(self):
        m=machine(0x14f7ac);m.zero(WIDGET,0x1a00);cmds=[];expected=[]
        for previous,current in itertools.product(range(8),repeat=2):
            m.store(WIDGET+0x9a0,4,previous);m.store(WIDGET+0x9cc,4,current);events={}
            def api(t):self.assertIn(t,(0x1516fc,0x1517e0));events[t]=m.r[8]
            m.api=api;m.invoke(0x14f7ac,WIDGET);counted(m)
            self.assertEqual(m.load(WIDGET+0x9a0,4),current)
            cmds.append(command('E',previous,current));expected.append([events.get(0x1516fc,0),events.get(0x1517e0,0)])
        self.compare(cmds,expected)

    def test_original_release_inside_callback_predicate(self):
        m=machine(0x14e434);m.zero(WIDGET,0xa30);m.zero(VTABLE,0x150);m.zero(OUTPUT,0x40)
        m.store(WIDGET+0x4c,4,VTABLE);m.store(VTABLE+0xd8,4,0x770000);cmds=[];expected=[]
        for event,inside,registered in itertools.product((5,8,9,10),(0,1),(0,1)):
            m.store(OUTPUT,2,event);m.store(OUTPUT+0x14,4,320);m.store(OUTPUT+0x18,4,160)
            m.store(WIDGET+0x59c,4,0x771000 if registered else 0);calls=[]
            def api(t):
                if t==0x14cfe4:m.r[2]=0x54000
                elif t==0x14efd0:pass
                elif t==0x14ef48:m.r[2]=0
                elif t==0x770000:m.r[2]=inside
                elif t==0x151524:
                    self.assertEqual((m.r[4],m.load(m.r[6],4)),(0x771000,12));calls.append(t)
                else:self.fail(hex(t))
            m.api=api;m.invoke(0x14e434,WIDGET,OUTPUT,0,0);counted(m)
            cmds.append(command('F',event,inside,registered));expected.append([len(calls)])
        self.compare(cmds,expected)

    def test_native_activation_unsupported_events_and_bridge_domain(self):
        # Library predicate excludes all other uint16 event codes. This is a
        # deliberately narrow API contract, not an oracle for their handlers.
        self.compare([command('F',n,1,1)for n in range(65536)],[[int(n in(8,9,10))]for n in range(65536)])
        for value in ('?\n','R 2 256 65 0 0\n','F 65536 1 1\n','S 1\n'):
            p=subprocess.run([str(self.exe)],input=value,text=True,env=self.env,capture_output=True,timeout=5)
            self.assertEqual(p.returncode,2)

if __name__=='__main__':
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(DifferentialTests)
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    report={'status':'passed'if result.wasSuccessful()else'failed','tests':result.testsRun,
            **TOTAL,'source_pins':pins(),'original_elf_sha256':hashlib.sha256(original()).hexdigest(),
            'native_executable_sha256':sha(DifferentialTests.exe),'build_command':DifferentialTests.build_command,
            'frozen_inputs_unchanged':DifferentialTests.before==pins(),
            'limits':'Host native versus bounded original integer execution; external driver/services, hit-test and navigation calls are fixtures. Held edge fields use bit extraction from original merged values. No capture routing, geometric navigation, target execution or PS2 visual equivalence is established.'}
    (HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n')
    raise SystemExit(0 if result.wasSuccessful()else 1)
