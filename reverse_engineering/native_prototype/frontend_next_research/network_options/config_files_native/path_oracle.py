"""Execute original NETCNF path composition and resolver instructions."""
from pathlib import Path
import hashlib,importlib.util,json,struct
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('storage_oracle',HERE.parent/'config_value_storage_native/source_oracle.py');base=importlib.util.module_from_spec(spec);spec.loader.exec_module(base)
ENV=0x510000;ARENA=0x520000;BASE=0x540000;PATH=0x541000;OUT=0x542000
def program():
    words,raw,pins=base.program();source=base.base.base.SOURCE;evidence=json.loads((source/'source_evidence.json').read_text())
    for address in (0x63e4,0x8f00):
        p=source/'source'/f'netcnf_{address:08x}.bin';data=p.read_bytes();row=next(r for r in evidence['functions'] if r['module']=='NETCNF' and r['address']==address)
        assert row['contiguous_listing_complete'] and len(data)==row['bytes'] and hashlib.sha256(data).hexdigest()==row['sha256']
        assert data==raw[0xa0+address:0xa0+address+len(data)]
        words.update(zip(range(address,address+len(data),4),struct.unpack('<'+str(len(data)//4)+'I',data)));pins[str(p)]=hashlib.sha256(data).hexdigest()
    return words,raw,pins
class Machine(base.Machine):
    def __init__(self,words,raw,environment,arena,base_text,path):
        super().__init__(words,raw,environment,arena,b'\0'*1024)
        self.ranges.extend([(BASE,BASE+4096,True),(PATH,PATH+4096,True),(OUT,OUT+4096,True)])
        self.put(BASE,base_text);self.put(PATH,path);self.put(OUT,b'\xa5'*4096)
def execute(header,environment,arena,base_text,path,program):
    words,raw,_=program;m=Machine(words,raw,environment,arena,base_text,path)
    kind,base_address,path_address,_=header
    if kind:m.r[4:6]=[ENV,path_address];entry=0x63e4
    else:m.r[4:7]=[base_address,path_address,OUT];entry=0x8f00
    returned=m.call(entry)&0xffffffff
    result=struct.pack('<4I',0,returned,m.zeros,0)
    result+=bytes(m.read(ENV+i,1) for i in range(0x870))+bytes(m.read(ARENA+i,1) for i in range(0x800))+bytes(m.read(OUT+i,1) for i in range(4096))
    return result,m
