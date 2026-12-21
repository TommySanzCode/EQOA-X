from pathlib import Path
import hashlib,importlib.util,json,struct
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('lookup_index_oracle',HERE.parent/'config_profiles_native/source_oracle.py');base=importlib.util.module_from_spec(spec);spec.loader.exec_module(base)
ENV=0x510000;INPUT_LABEL=0x543000;FILE=0x590000;GLOBAL=0xb000;GLOBAL_BYTES=0x3800;INDEX=0xa584;LOCK=0xac70
SOURCE=HERE.parent/'config_environments'
def program():
    words,raw,pins=base.program();ev=json.loads((SOURCE/'source_evidence.json').read_text())
    for address in (0x15c4,0x24c8):
        p=SOURCE/'source'/f'netcnf_{address:08x}.bin';data=p.read_bytes();row=next(r for r in ev['functions']if r['module']=='NETCNF'and r['address']==address)
        assert row['contiguous_listing_complete']and len(data)==row['bytes']and hashlib.sha256(data).hexdigest()==row['sha256']and data==raw[0xa0+address:0xa0+address+len(data)]
        words.update(zip(range(address,address+len(data),4),struct.unpack('<'+str(len(data)//4)+'I',data)));pins[str(p)]=hashlib.sha256(data).hexdigest()
    return words,raw,pins
class Machine(base.Machine):
    def __init__(self,p,header,device,label,document,environment,memory):
        super().__init__(p,device);self.header=header;self.events=[]
        self.ranges.extend([(GLOBAL,GLOBAL+GLOBAL_BYTES,True),(INPUT_LABEL,INPUT_LABEL+4096,True),(FILE,FILE+4096,True),(INDEX,INDEX+4,True),(LOCK,LOCK+4,True)])
        self.put(INPUT_LABEL,label);self.put(FILE,document);self.put(ENV,environment);self.put(GLOBAL,memory);self.write(INDEX,0,4);self.write(LOCK,0xa5a5a5a5,4)
    def external(self,address):
        if address not in (0x2170,0x911c,0x90cc,0x9124,0x6c80,0x9184,0x91b4):return super().external(address)
        assert self.pending is None;self.calls.append(address);a,b=self.r[4:6];self.r[2]=0
        if address==0x2170:
            assert a==0xbc60 and b==INDEX;self.events.append([1,a,b]);self.r[2]=self.header[2]
            if not self.r[2]&0x80000000 and self.r[2]:self.write(INDEX,FILE,4)
        elif address==0x911c:assert a==LOCK;self.write(a,0x12345678,4);self.events.append([2,a,0])
        elif address==0x90cc:assert a==FILE;self.events.append([3,a,0])
        elif address==0x9124:assert a==0x12345678;self.events.append([4,a,0])
        elif address==0x6c80:assert a==ENV;self.events.append([5,a,0]);self.r[2]=self.header[3]
        elif address==0x9184:self.r[2]=4 if 48<=a<=57 else 0
        else:
            left,right=self.cstring(a),self.cstring(b);self.r[2]=0 if left==right else 1 if left>right else 0xffffffff
        self.r[0]=0
def execute(header,device,label,document,environment,memory,p):
    m=Machine(p,header,device,label,document,environment,memory);m.r[4:8]=[base.NAME,header[0],0 if header[1]else INPUT_LABEL,ENV];result=m.call(0x24c8)&0xffffffff
    assert len(m.events)<=16
    output=struct.pack('<2I',0,result)+bytes(m.read(ENV+i,1)for i in range(0x870))+bytes(m.read(GLOBAL+i,1)for i in range(GLOBAL_BYTES))
    output+=struct.pack('<3I',m.read(INDEX,4),m.read(LOCK,4),len(m.events))+b''.join(struct.pack('<3I',*e)for e in m.events)+bytes(12*(16-len(m.events)))
    assert len(output)==16708;return output,m
