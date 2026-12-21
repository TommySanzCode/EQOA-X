"""Compare original installed query/copy bytes with the immutable native adapter."""
from pathlib import Path
import json,os,random,subprocess,sys,unittest
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
from original import Machine
from source import sha
ASSETS=HERE.parent/'font_recovery/assets'
FONTS={'JAPANESE.PF':'34f247da307de6cd84d38b7140d798bad973f6de36c2c93a177f3c8ca15ccb8e','EUROPEAN.PF':'cc5ac482af92a57150316788810c287460ead46a94e47b90bae3ff4338d9c03e'}
TOTAL=dict(cases=0,bytes_compared=0,original_instructions=0)
class Tests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.host=HERE/'native/host';cls.host.mkdir(exist_ok=True);cc=Path('C:/msys64/mingw64/bin/g++.exe');cls.env=dict(os.environ);cls.env['PATH']=str(cc.parent)+os.pathsep+cls.env['PATH']
  r=subprocess.run([str(cc),'-std=c++17','-O2','-Wall','-Wextra','-Werror','-pedantic',str(HERE/'native/backend.cpp'),str(HERE/'native/driver.cpp'),'-o',str(cls.host/'driver.exe')],env=cls.env,text=True,capture_output=True,timeout=60);(cls.host/'compile.log').write_text(r.stdout+r.stderr);r.check_returncode()
 def compare(self,header,alignment,installed=True,present=True):
  m=Machine(header if present else None);steps=m.install();token,result,expected,used=m.query(alignment,installed);steps+=used
  line=' '.join(map(str,[alignment,int(installed),int(present),*header]))+'\n'
  p=subprocess.run([str(self.host/'driver.exe')],input=line,env=self.env,text=True,capture_output=True,timeout=30);self.assertEqual(p.returncode,0,p.stderr);v=list(map(int,p.stdout.split()))
  self.assertEqual(v[0:3],[0,token,result]);self.assertEqual(bytes(v[4:]),expected)
  self.assertEqual(v[3],header[0x10:0x50].index(0)+1 if installed and present else 0)
  TOTAL['cases']+=1;TOTAL['bytes_compared']+=len(expected);TOTAL['original_instructions']+=steps
 def test_both_actual_collections_all_copy_alignments(self):
  for name,pin in FONTS.items():
   self.assertEqual(sha(ASSETS/name),pin);header=(ASSETS/name).read_bytes()[:128]
   for alignment in range(16):self.compare(header,alignment)
 def test_header_name_and_halfword_wrap_boundaries(self):
  rng=random.Random(0x1002a8)
  for length in(0,1,7,8,15,16,31,32,62,63):
   for low,high in((0,0),(0xffff,0x8000),(0x7fff,0xf123),(25,0xfffe)):
    header=bytearray(128);header[0x10:0x10+length]=bytes(rng.randrange(1,256)for _ in range(length));header[0x50:0x54]=low.to_bytes(2,'little')+high.to_bytes(2,'little')
    for alignment in(0,1,8):self.compare(header,alignment)
 def test_no_collection_and_no_installed_callback_preserve_bytes(self):
  header=(ASSETS/'JAPANESE.PF').read_bytes()[:128]
  for alignment in(0,1,8,15):
   self.compare(header,alignment,False,True);self.compare(header,alignment,True,False);self.compare(header,alignment,False,False)
if __name__=='__main__':
 result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests));files=[Path(__file__),HERE/'original.py',HERE/'source.py',HERE/'source_evidence.json',HERE/'source_words.json',HERE/'native/backend.hpp',HERE/'native/backend.cpp',HERE/'native/driver.cpp']
 report=dict(status='passed'if result.wasSuccessful()else'failed',tests=result.testsRun,**TOTAL,source_pins={str(p):sha(p)for p in files},font_pins={str(ASSETS/name):pin for name,pin in FONTS.items()},emulator_executed=False,
  scope='Actual100718 table construction,152818 install/100228 initialization and152abc/152ae8 backend queries execute original instructions against an explicit existing PFont manager/header. Actual PF file hashes and all destination bytes are compared; runtime PFont allocation/loading is outside this query adapter.')
 (HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items()if k not in('source_pins','font_pins')}));sys.exit(0 if result.wasSuccessful()else 1)
