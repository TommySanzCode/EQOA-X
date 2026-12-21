"""Actual C++ cursor adapter versus original-word effects, with explicit boundaries."""
from pathlib import Path
import hashlib,itertools,json,os,random,subprocess,sys,unittest
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;PARENT=HERE.parent;sys.path.insert(0,str(PARENT))
from original import routing_machine,ROOT,VTABLE,WIDGET,CURRENT,DEFERRED,PENDING,TARGET,BLOCKED,ELIGIBLE,route
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
class NativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.host=HERE/'host';cls.host.mkdir(exist_ok=True);cls.env=dict(os.environ);cls.env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+cls.env.get('PATH','')
        cls.pins={str(p):sha(p)for p in(HERE/'cursor.hpp',HERE/'bridge.cpp',HERE/'driver.cpp',PARENT/'original.py',PARENT/'source_evidence.json')}
        cmd=['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror','-fno-exceptions','-fno-rtti',str(HERE/'bridge.cpp'),str(HERE/'driver.cpp'),'-o',str(cls.host/'driver.exe')]
        r=subprocess.run(cmd,env=cls.env,capture_output=True,text=True,timeout=60);(cls.host/'compile.log').write_text(r.stdout+r.stderr);r.check_returncode();cls.cases=0;cls.instructions=0
    def execute(self,inputs):
        r=subprocess.run([str(self.host/'driver.exe')],input=''.join(' '.join(str(v&0xffffffff)for v in row)+'\n'for row in inputs),env=self.env,capture_output=True,text=True,timeout=30);r.check_returncode()
        rows=[list(map(int,line.split()))for line in r.stdout.splitlines()];self.assertEqual(len(rows),len(inputs));return rows
    def test_consume_matches_original_tail(self):
        rng=random.Random(0x138630);inputs=[];expected=[]
        for blocked,eligible,pending in itertools.product((0,1),(0,1),(0,1,7)):
            for i in range(16):
                g=[rng.getrandbits(32)for _ in range(4)];old=[rng.getrandbits(32),rng.getrandbits(32)];deferred=WIDGET if i else 0
                m=routing_machine();m.store(BLOCKED,4,blocked);m.store(ELIGIBLE,4,eligible);m.store(DEFERRED,4,deferred);m.store(PENDING,4,pending)
                for k,v in enumerate(old):m.store(TARGET+k*4,4,v)
                m.zero(0x80000,80);m.store(0x80048,8,0xfffffffc)
                def api(target):
                    self.assertIn(target,(0x700010,0x700020));pair=g[:2]if target==0x700010 else g[2:]
                    m.store(m.r[5],4,pair[0]);m.store(m.r[6],4,pair[1])
                m.api=api;m.invoke(0x138610)
                inputs.append([0,deferred,pending,*old,blocked,eligible,*g,1])
                expected.append([m.load(DEFERRED,4),m.load(PENDING,4),*m.values(TARGET,2)])
                NativeTests.cases+=1;NativeTests.instructions+=m.steps
        for got,want in zip(self.execute(inputs),expected):self.assertEqual(got[:4],want)
    def test_motion_matches_original_pending_packet(self):
        inputs=[];expected=[]
        for dx,dy,primary in itertools.product(range(-4,5),range(-4,5),(0,1)):
            m=routing_machine();current=[0,0xffffffff];target=[dx&0xffffffff,(0xffffffff+dy)&0xffffffff]
            m.store(PENDING,4,1)
            for k in range(2):m.store(CURRENT+k*4,4,current[k]);m.store(TARGET+k*4,4,target[k])
            route(m,0x20 if primary else 0)
            inputs.append([1,0,1,*target,0,0,*current,primary,0,0])
            expected.append([0,m.load(PENDING,4),*target,1,*m.values(ROOT+0x9c0,2),m.load(ROOT+0x9cc,4)])
            NativeTests.cases+=1;NativeTests.instructions+=m.steps
        self.assertEqual(self.execute(inputs),expected)
    def test_authored_missing_geometry_and_inactive_motion_boundaries(self):
        rows=self.execute([[0,WIDGET,7,11,12,0,1,0,0,0,0,0],[1,WIDGET,0,11,12,0,0,5,6,1,0,0]])
        self.assertEqual(rows,[[WIDGET,7,11,12,4,0,0,0],[WIDGET,0,11,12,0,0,0,0]])
    def test_inputs_unchanged(self):self.assertTrue(all(sha(p)==h for p,h in self.pins.items()))
if __name__=='__main__':
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(NativeTests))
    report=dict(status='passed'if result.wasSuccessful()else'failed',tests=result.testsRun,original_cases=NativeTests.cases,original_instructions=NativeTests.instructions,native_boundaries=2,source_pins=NativeTests.pins,host_executable_sha256=sha(NativeTests.host/'driver.exe'),target_executed=False)
    (HERE/'host/verification.json').write_text(json.dumps(report,indent=2)+'\n');raise SystemExit(0 if result.wasSuccessful()else 1)
