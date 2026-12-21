"""Native scheduler versus original MIPS; controlled callbacks/container services."""
from pathlib import Path
import ctypes as C,hashlib,json,os,random,subprocess,sys,unittest
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;CONTRACT=HERE.parent/'initial_tasks_contract'
sys.path.insert(0,str(CONTRACT))
from original import Original,TEMP,LOCKS,BLOCKED
from source import sha
U=C.c_uint32;PTR=C.POINTER(U);CB=lambda i:0x70000000+i*4
COUNTS=dict(states=0,words=0,original_instructions=0,cases=0)
def words(w):return (U*len(w))(*w)
def record(flags=0,initialize=0,update=1,complete=0,counter=0):
    return [flags,0x55555555,0x24681357,0x13572468,counter,CB(initialize) if initialize else 0,CB(update) if update else 0,CB(complete) if complete else 0]
def build():
    (HERE/'host').mkdir(exist_ok=True)
    command=['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-shared','-static-libgcc','-static-libstdc++','-Wall','-Wextra','-Werror',str(HERE/'tasks.cpp'),str(HERE/'test_bridge.cpp'),'-o',str(HERE/'host/tasks.dll')]
    env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
    p=subprocess.run(command,env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=60)
    (HERE/'host/build.log').write_text(p.stdout);p.check_returncode()
    directory=os.add_dll_directory('C:/msys64/mingw64/bin')
    d=C.CDLL(str(HERE/'host/tasks.dll'));d._directory=directory
    d.reset.argtypes=[U,U,U];d.reset.restype=U;d.configure.argtypes=[U,C.c_int64,U,U,U,PTR]
    d.operation.argtypes=[U,PTR,U];d.operation.restype=U
    d.snapshot.argtypes=[PTR];d.snapshot.restype=U;d.drain_events.argtypes=[PTR];d.drain_events.restype=U
    d.constructor.argtypes=[PTR,U,U,U,U]
    d.queue_record.argtypes=[U,PTR]
    return d
class Pair:
    def __init__(self,d,seed=0,blocked=0,capacity=1024):
        self.d=d;assert d.reset(capacity,seed,blocked)==0;self.o=Original(seed,blocked);self.buffer=(U*32768)()
        for i in range(32):self.configure(i)
        COUNTS['cases']+=1;self.check()
    def configure(self,i,result=0,field=8,value=0,action=0,child=None):
        self.o.configure(i,result,field,value,action,child);self.d.configure(i,result,field,value,action,words(child) if child else None)
    def actual(self):n=self.d.snapshot(self.buffer);return list(self.buffer[:n])
    def events(self):n=self.d.drain_events(self.buffer);return [list(self.buffer[i:i+12]) for i in range(0,n,12)]
    def check(self):
        actual=self.actual();expected=self.o.snapshot()
        if actual!=expected:
            different=[(i,a,b) for i,(a,b) in enumerate(zip(actual,expected)) if a!=b]
            raise AssertionError(('state mismatch',different[:20],len(actual),len(expected)))
        assert self.events()==self.o.drain_events(),'ordered callback/service events differ'
        COUNTS['states']+=1;COUNTS['words']+=len(actual)
    def op(self,op,w=None,arg=0):
        result=self.d.operation(op,words(w) if w else None,arg);expected=self.o.operation(op,w,arg)
        assert result==expected,(op,result,expected);self.check();return result
    def done(self):COUNTS['original_instructions']+=self.o.instructions
class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.d=build()
    def test_constructor_exact_partial_writes(self):
        p=Pair(self.d,seed=0x400)
        for flags in [0,1,2,0xffffffff]:
            w=[0x10304050+i for i in range(8)];a=words(w)
            self.d.constructor(a,flags,CB(2),CB(3),CB(4));p.o.put(TEMP,w)
            p.o.invoke(0x117e88,TEMP,flags,CB(2),CB(3),CB(4))
            self.assertEqual(list(a),p.o.record(TEMP));self.assertEqual(a[1],w[1]);self.assertEqual(a[3],w[3])
        p.done()
    def test_exact_result_and_counter_wrap(self):
        for result in [0,1,2,-1,0x100000001,-0x7fffffffffffffff,0x7fffffffffffffff]:
            p=Pair(self.d,seed=0x400,blocked=0);p.configure(1,result=result);p.configure(3,result=99)
            p.op(0,record(flags=1,initialize=2,complete=3,counter=0xffffffff))
            p.op(1,record(flags=1,initialize=2,complete=3,counter=0xffffffff))
            p.op(2);p.op(2)
            self.assertEqual(p.actual()[1],0 if result==1 else 1)
            p.done()
    def test_deferred_queue_initializer_and_live_callbacks(self):
        p=Pair(self.d);p.configure(2,field=6,value=CB(4));p.configure(4,result=1,field=7,value=CB(5))
        p.configure(3,result=1,field=7,value=CB(5));p.configure(1,result=1)
        p.op(1,record(flags=1,initialize=2,update=3,complete=6))
        self.assertEqual(p.actual()[2],0xffffffff);p.op(2);self.assertEqual(p.actual()[1],0)
        self.assertEqual(p.actual()[2],0);p.op(2);self.assertEqual(p.actual()[2],0xffffffff)
        # Completion reads the lock after the callback, leaving the original
        # owned lock untouched when a callback deliberately replaces that word.
        p.op(6,arg=1|(1<<8));p.configure(5,field=1,value=1)
        p.op(0,record(flags=1,initialize=0,update=3,complete=6));p.op(2)
        self.assertEqual(p.actual()[6],1);self.assertEqual(p.actual()[7],0)
        p.done()
    def test_live_scan_and_captured_queue_pointer(self):
        p=Pair(self.d);p.configure(1,result=1,action=1,child=record(update=2));p.configure(2,result=1)
        p.op(0,record());p.op(2) # Later new slot runs in same dispatch.
        self.assertEqual(p.actual()[262+8+4],1)
        p.done()
        p=Pair(self.d);p.configure(1);p.configure(2,action=1,child=record(update=3));p.configure(3,result=1)
        p.op(0,record());p.op(0,record(update=2));p.op(3,arg=0);p.op(2)
        self.assertEqual(p.actual()[262+4],0);p.op(2);self.assertEqual(p.actual()[262+4],1)
        p.done()
        p=Pair(self.d);p.configure(2,action=2,child=record(initialize=3,update=4));p.configure(1,result=1);p.configure(4,result=1)
        p.op(1,record(initialize=2));p.op(2);self.assertEqual(p.actual()[1],1)
        self.assertEqual(p.actual()[-4],0);p.op(2);self.assertEqual(p.actual()[1],0);p.done()
    def test_pause_sampled_once_and_serial_wrap(self):
        p=Pair(self.d);p.configure(1,result=1,action=5);p.configure(2,result=1)
        p.op(0,record());p.op(0,record(update=2));p.op(1,record(update=2));p.op(2)
        self.assertEqual(p.actual()[1],0);self.assertEqual(p.actual()[4],1)
        p.op(1,record());before=p.actual();p.op(2);self.assertEqual(p.actual(),before);p.op(5,arg=0)
        p.op(7,arg=999);p.op(1,record(update=2));p.op(1,record(update=2));self.assertEqual(p.actual()[3],1)
        p.op(2);p.op(2);p.op(2);p.op(2);p.done()
    def test_shared_locks_not_cleared_or_reconciled(self):
        p=Pair(self.d,blocked=0x101);p.configure(1,result=1)
        p.op(0,record(flags=1));p.op(1,record(flags=1));p.op(2)
        self.assertEqual(p.actual()[5],1);self.assertEqual(p.actual()[9],1);p.done()
    def test_entire_serial_domain_and_container_growth(self):
        p=Pair(self.d);p.configure(1,result=1)
        for i in range(1001):
            p.op(1,record());self.assertEqual(p.actual()[-5],i%1000)
        self.assertEqual(p.actual()[3],1)
        for _ in range(1001):p.op(2)
        self.assertEqual(p.actual()[1],0);p.op(2);self.assertEqual(p.actual()[2],0xffffffff);p.done()
    def test_full_parallel_and_zero_update(self):
        p=Pair(self.d);p.configure(1,result=1)
        for _ in range(256):p.op(0,record(flags=1))
        self.assertEqual(sum(p.actual()[6:262]),256);p.op(2);p.done()
        p=Pair(self.d);p.op(0,record(flags=1,initialize=2,update=0));p.op(2)
        self.assertEqual(p.actual()[262+4],0);p.op(3,arg=0);p.done()
    def test_randomized_callback_values_and_record_states(self):
        rng=random.Random(0x117de0)
        for _ in range(12):
            p=Pair(self.d,seed=rng.getrandbits(20),blocked=rng.randrange(2))
            for i in range(1,10):p.configure(i,result=rng.choice([0,1,1,2,-1,0x100000001]))
            for _ in range(16):
                r=record(flags=rng.randrange(4),initialize=rng.randrange(5),update=rng.randrange(1,8),complete=rng.randrange(4),counter=rng.getrandbits(32))
                p.op(rng.randrange(2),r)
                for _ in range(rng.randrange(3)):p.op(2)
            p.done()
    def test_native_faults_are_sticky(self):
        d=self.d;buf=(U*32768)()
        def snap():n=d.snapshot(buf);return list(buf[:n])
        for action,status in [(3,11),(4,10)]:
            self.assertEqual(d.reset(10,0,0),0);d.configure(1,1,8,0,action,None)
            d.operation(0,words(record(flags=1)),0);self.assertEqual(d.operation(2,None,0),status)
            before=snap();self.assertEqual(d.operation(2,None,0),status);self.assertEqual(snap(),before)
            self.assertEqual(before[6],1) # Failure has not fabricated completion.
        self.assertEqual(d.reset(10,0,0),0)
        for i in range(10):self.assertEqual(d.operation(1,words(record(flags=1)),0),0)
        before=snap();self.assertEqual(d.operation(1,words(record(flags=1)),0),6)
        after=snap();self.assertEqual(before[1:],after[1:])
        self.assertEqual(d.reset(10,0,0),0)
        for i in range(256):d.operation(6,None,i|(1<<8))
        self.assertEqual(d.operation(0,words(record(flags=1)),0),0xffffffff);self.assertEqual(snap()[0],7)
        self.assertEqual(d.reset(9,0,0),3)
        self.assertEqual(d.reset(10,0,0),0);self.assertEqual(d.operation(4,None,0),8)
        for action,status in [(1,10),(2,11),(3,10)]:
            self.assertEqual(d.reset(10,0,0),0);d.operation(8,None,action)
            d.operation(0,words(record(flags=1)),0);self.assertEqual(snap()[0],status)
            before=snap();d.operation(2,None,0);self.assertEqual(snap(),before)
            self.assertEqual(before[6],1);self.assertEqual(before[262+6],0)
    def test_root_hook_enqueue_cannot_overrun_borrowed_queue(self):
        d=self.d;buf=(U*32768)()
        def snap():n=d.snapshot(buf);return list(buf[:n])
        p=Pair(d);p.configure(1,result=1);p.op(8,arg=4);p.op(1,record(flags=1));p.op(2);p.op(2);p.done()
        self.assertEqual(d.reset(10,0,0),0)
        for _ in range(9):self.assertEqual(d.operation(1,words(record()),0),0)
        tail=words([0]*8);d.queue_record(10,tail);before_tail=list(tail)
        d.operation(8,None,4) # Actual successful nested enqueue during root capture.
        self.assertEqual(d.operation(1,words(record(flags=1)),0),6)
        after=snap();self.assertEqual(after[1],10);self.assertEqual(after[3],10)
        self.assertEqual(after[5:7],[1,1]);self.assertEqual(after[-2],CB(1))
        self.assertEqual(d.operation(2,None,0),6);self.assertEqual(snap(),after)
        d.queue_record(10,tail);self.assertEqual(list(tail),before_tail)
if __name__=='__main__':
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(Tests);result=unittest.TextTestRunner(verbosity=2).run(suite)
    report=dict(status='passed' if result.wasSuccessful() else 'failed',tests=result.testsRun,**COUNTS,
        scope='Actual native host code compared with original integer instructions, controlled callback and allocation/container service fixtures. No target execution, real device IO, frame timing or PS2 framebuffer parity.',
        source_pins={str(p):sha(p) for p in [HERE/'tasks.cpp',HERE/'tasks.hpp',HERE/'test_bridge.cpp',Path(__file__),CONTRACT/'source.py',CONTRACT/'original.py',CONTRACT/'source_evidence_v2.json',HERE.parent/'animation_contract/original_integer.py']})
    (HERE/'host/verification.json').write_text(json.dumps(report,indent=2)+'\n')
    if not result.wasSuccessful():sys.exit(1)
