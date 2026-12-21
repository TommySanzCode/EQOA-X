"""Pin original words directly to the supplied ELF; execute delay slots independently."""
from pathlib import Path
import hashlib,importlib.util,json,struct,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
def load(name,path):
 s=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
elf=load('geometry_elf',BASE/'initial_input_contract/source_pin.py')
integer=load('geometry_integer',BASE/'initial_input_contract/original_integer.py')
RANGES={0x14e194:112,0x14e218:124,0x14e390:72,0x14cfe4:88,0x14b164:68,0x152360:80,0x1516ac:80,0x151ee8:116,0x14d18c:44,0x14d1b8:44,0x14ebb0:12,0x14ebbc:12,
 0x150bf0:168,0x150c98:36,0x150ad0:20,0x150ae4:188,0x14d160:44,0x14d208:44,0x14d734:8,0x14d73c:8,
 0x150cbc:76,0x15268c:100}
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def program():
 data=elf.original();words={};report=[]
 for a,n in RANGES.items():
  raw=elf.raw(data,a,n);words.update(zip(range(a,a+n,4),struct.unpack('<'+'I'*(n//4),raw)))
  report.append(dict(address=a,bytes=n,hex=raw.hex(),sha256=hashlib.sha256(raw).hexdigest()))
 return words,dict(elf=str(elf.ELF),elf_sha256=elf.ELF_SHA,ranges=report,original_words=len(words),inputs={str(p):sha(p)for p in (BASE/'initial_input_contract/source_pin.py',BASE/'initial_input_contract/original_integer.py')})
if __name__=='__main__':
 _,report=program();(HERE/'source_evidence.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(dict(original_words=report['original_words'],routines=len(RANGES))))
