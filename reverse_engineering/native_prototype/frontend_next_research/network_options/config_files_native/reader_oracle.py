"""Original plain/identity reader, seek mapping and rotation helpers."""
from pathlib import Path
import hashlib,importlib.util,json,struct
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('reader_loader_oracle',HERE.parent/'config_loader_native/source_oracle.py');base=importlib.util.module_from_spec(spec);spec.loader.exec_module(base)
FILE=0x560000;NAME=0x570000
def program():
    words,raw,pins=base.program();ev=json.loads((base.SOURCE/'source_evidence.json').read_text())
    for address in (0xcb0,0x1118,0x1250,0x12d4,0x1374,0x13c4):
        p=base.SOURCE/'source'/f'netcnf_{address:08x}.bin';data=p.read_bytes();row=next(r for r in ev['functions'] if r['module']=='NETCNF' and r['address']==address)
        assert row['contiguous_listing_complete'] and len(data)==row['bytes'] and hashlib.sha256(data).hexdigest()==row['sha256']
        assert data==raw[0xa0+address:0xa0+address+len(data)]
        words.update(zip(range(address,address+len(data),4),struct.unpack('<'+str(len(data)//4)+'I',data)));pins[str(p)]=hashlib.sha256(data).hexdigest()
    return words,raw,pins
class Machine(base.Machine):
    def __init__(self,p,h,identity,data):
        words,raw,_=p;base.base.Machine.__init__(self,words,raw,bytes(0x870),bytes(0x800),bytes(1028))
        self.ranges.extend([(0xac00,0xac30,True),(FILE,FILE+1024,True),(NAME,NAME+16,False)])
        for i in range(0x30):self.write(0xac00+i,0xa5,1)
        self.put(FILE,b'\xa5'*1024)
        for i,b in enumerate(b'mc0:/fixture\0'):self.mem[NAME+i]=b
        self.h=h;self.identity=identity;self.data=data;self.position=0;self.read_count=0;self.events=[]
    def instruction(self,pc,delay=False):
        w=self.words[pc];op=w>>26
        if op not in (37,41):return super().instruction(pc,delay)
        self.steps+=1;self.visited.add(pc);r=self.r[:];rs=(w>>21)&31;rt=(w>>16)&31
        address=(r[rs]+base.base.base.core.signed(w,16))&0xffffffff
        assert address%2==0
        pending=(rt,self.read(address,2)) if op==37 else None
        if op==41:self.write(address,r[rt]&0xffff,2)
        if self.pending:self.r[self.pending[0]]=self.pending[1]&0xffffffff
        self.pending=pending;self.r[0]=0;return pc+4
    def event(self,k,a=0,b=0,c=0):self.events.append([k,a,b,c])
    def external(self,address):
        assert self.pending is None;self.calls.append(address);a,b,c=self.r[4:7];h=self.h;self.r[2]=0
        if address==0x92b8:
            assert a==0xac20;self.event(1);self.put(a,self.identity);self.write(b,h[8],4);self.r[2]=h[7]
        elif address==0x91f8:self.event(2,a,b);assert a==NAME and b==1;self.r[2]=h[1]
        elif address==0x9218:
            assert b==0 and c in (0,2);self.event(3 if c==2 else 4,a,b,c);self.r[2]=h[2] if c==2 else h[3]
            if c==0 and not(self.r[2]&0x80000000):self.position=0
        elif address==0x911c:self.event(5,a);assert a==0xac00;self.write(a,0x12345678,4)
        elif address==0x90c4:self.event(6,b);assert a==0 and c==0 and b<=1024;self.r[2]=FILE if h[6] else 0
        elif address==0x9124:self.event(7,a)
        elif address==0x9208:
            offset=b-FILE;self.event(8,a,offset,c);self.read_count+=1
            if self.read_count==h[5] and h[4]&0x80000000:self.r[2]=h[4]
            else:
                count=min(c,len(self.data)-self.position)
                if not h[0] and h[9]!=0xffffffff:count=min(count,h[9])
                assert count>=0;self.put(b,self.data[self.position:self.position+count]);self.position+=count;self.r[2]=count
        elif address==0x90cc:self.event(9,a)
        elif address==0x9200:self.event(10,a);self.r[2]=h[11]
        else:raise AssertionError(('Unexpected reader service',hex(address),a,b,c))
        self.r[0]=0
def execute(h,identity,data,p):
    m=Machine(p,h,identity,data);out=m.STACK+8;m.write(out,h[10],4);m.r[4:6]=[NAME,out]
    returned=m.call(0xcb0 if h[0] else 0x1118)&0xffffffff
    result=struct.pack('<8I',0,0,returned,m.read(out,4),len(m.events),m.read(0xac00,4),0,0)
    result+=bytes(m.read(0xac20+i,1) for i in range(8))+bytes(m.read(0xac08+i,1) for i in range(24))+bytes(m.read(FILE+i,1) for i in range(1024))
    result+=b''.join(struct.pack('<4I',*e) for e in m.events)
    return result,m
