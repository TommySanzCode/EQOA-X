"""Exhaustive native sample integer products versus independent binary32 multiplication.

This validates the finite numerical model for every fixed-angle table sample
and every admitted signed radius; it is not original PS2 FPU runtime evidence.
Run test_source.py first to build/pin the actual production math in host.dll.
"""
from pathlib import Path
import ctypes,hashlib,json,os,re,struct
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
pins={str(p):sha(p)for p in(Path(__file__),HERE/'mesh.cpp',HERE/'mesh.hpp',HERE/'sample_math.hpp',HERE/'bridge.cpp',HERE/'host.dll',BASE/'rounded_pointer_native/sample_words.hpp',BASE/'rounded_pointer_native/sample_provenance.json')}
source=json.loads((HERE/'verification.json').read_text());assert source['status']=='passed'
for p,h in source['source_pins'].items():assert sha(p)==h,p
words=sorted({int(w,16)for w in re.findall(r'0x([0-9a-fA-F]{8})', (BASE/'rounded_pointer_native/sample_words.hpp').read_text())});minimum,maximum=-65535,65535;count=maximum-minimum+1
dll_directory=os.add_dll_directory('C:/msys64/mingw64/bin');lib=ctypes.CDLL(str(HERE/'host.dll'));lib.pane_mesh_sample_products.argtypes=[ctypes.c_int32,ctypes.c_int32,ctypes.c_uint32,ctypes.POINTER(ctypes.c_int32)];lib.pane_mesh_sample_products.restype=None;out=(ctypes.c_int32*count)();digest=hashlib.sha256();checked=0
for word in words:
 lib.pane_mesh_sample_products(minimum,maximum,word,out);sample=struct.unpack('<f',struct.pack('<I',word))[0]
 for i,radius in enumerate(range(minimum,maximum+1)):
  expected=int(struct.unpack('<f',struct.pack('<f',radius*sample))[0]);assert out[i]==expected,(hex(word),radius,out[i],expected)
 checked+=count;digest.update(bytes(out))
assert all(sha(p)==h for p,h in pins.items())
report=dict(status='passed',products=checked,unique_samples=len(words),radius_minimum=minimum,radius_maximum=maximum,actual_sha256=digest.hexdigest(),source_pins=pins,scope=__doc__)
(HERE/'product_verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps({k:v for k,v in report.items()if k!='source_pins'}))
