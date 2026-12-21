from pathlib import Path
import hashlib,importlib.util,json,struct
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('record_index_oracle',HERE/'source_oracle.py');base=importlib.util.module_from_spec(spec);spec.loader.exec_module(base)
RECORDS=0x580000;FILE=0x590000;DEVICE=0xbc60
def program():
    words,raw,pins=base.program();source=base.base.base.base.base.SOURCE;ev=json.loads((source/'source_evidence.json').read_text());p=source/'source/netcnf_00002344.bin';data=p.read_bytes();row=next(r for r in ev['functions']if r['module']=='NETCNF'and r['address']==0x2344)
    assert row['contiguous_listing_complete']and len(data)==row['bytes']and hashlib.sha256(data).hexdigest()==row['sha256']and data==raw[0xa0+0x2344:0xa0+0x2344+len(data)]
    words.update(zip(range(0x2344,0x2344+len(data),4),struct.unpack('<'+str(len(data)//4)+'I',data)));pins[str(p)]=hashlib.sha256(data).hexdigest();return words,raw,pins
class Machine(base.Machine):
    def __init__(self,p,text,type,listing):
        super().__init__(p,b'mc0:\0'+b'\xa5'*4091);self.text=text;self.type=type;self.listing=listing;self.events=[]
        self.ranges.extend([(DEVICE,DEVICE+1024,True),(FILE,FILE+4096,True),(RECORDS,RECORDS+16*0x208,True),(0xa580,0xa584,True),(0xac70,0xac74,True)])
        self.put(DEVICE,b'\xa5'*1024);self.put(FILE,text);self.put(RECORDS,b'\xa5'*(16*0x208));self.write(0xa580,0,4);self.write(0xac70,0xa5a5a5a5,4)
    def external(self,address):
        if address not in (0x2170,0x911c,0x90cc,0x9124):return super().external(address)
        assert self.pending is None;self.calls.append(address);a,b=self.r[4:6];self.r[2]=0
        if address==0x2170:
            assert self.cstring(a)==b'mc0:/BWNETCNF/BWNETCNF' and b==0xa580;self.write(b,FILE,4);self.r[2]=len(self.cstring(FILE))
        elif address==0x911c:assert a==0xac70;self.write(a,0x12345678,4);self.events.append([1,a])
        elif address==0x90cc:assert a==FILE;self.events.append([2,a])
        else:assert a==0x12345678;self.events.append([3,a])
        self.r[0]=0
def execute(text,type,listing,p):
    m=Machine(p,text,type,listing);m.r[4:7]=[base.NAME,type&0xffffffff,RECORDS if listing else 0];result=m.call(0x2344)&0xffffffff
    output=struct.pack('<2I',0,result)+bytes(m.read(DEVICE+i,1)for i in range(1024))+bytes(m.read(base.SCRATCH+i,1)for i in range(1024))+bytes(m.read(RECORDS+i,1)for i in range(16*0x208))
    return output,m
