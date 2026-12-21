from pathlib import Path
import hashlib,importlib.util,json,struct
HERE=Path(__file__).resolve().parent;SOURCE=HERE.parent/'config_environments'
spec=importlib.util.spec_from_file_location('ez_isa',HERE.parent/'config_parser_native/source_oracle.py');base=importlib.util.module_from_spec(spec);spec.loader.exec_module(base)
REQUEST=0x541000;RECORDS=0x580000;OUTPUT=0x590000;DEST=0x570000;ROOT=0x5c0000;NODE=0x5c0100;ATTACH=0x5c0200;DEVICE_REF=0x5a0000;NETWORK_REF=0x5a0100
def program():
    raw=(SOURCE/'source/eznetcnf.original.irx').read_bytes();assert hashlib.sha256(raw).hexdigest()=='cc0ae42bcceb602d4195896e17257fa2c4937520546d580e32ce4d9effcef761'
    evidence=json.loads((SOURCE/'source_evidence.json').read_text());words={};pins={str(SOURCE/'source/eznetcnf.original.irx'):hashlib.sha256(raw).hexdigest(),str(SOURCE/'source_evidence.json'):hashlib.sha256((SOURCE/'source_evidence.json').read_bytes()).hexdigest()}
    for address in (0x88,0x1c0):
        p=SOURCE/'source'/f'eznetcnf_{address:08x}.bin';data=p.read_bytes();row=next(r for r in evidence['functions']if r['module']=='EZNETCNF'and r['address']==address)
        assert row['contiguous_listing_complete']and len(data)==row['bytes']and hashlib.sha256(data).hexdigest()==row['sha256']and data==raw[0xa0+address:0xa0+address+len(data)]
        words.update(zip(range(address,address+len(data),4),struct.unpack('<'+str(len(data)//4)+'I',data)));pins[str(p)]=hashlib.sha256(data).hexdigest()
    return words,raw,pins
class Machine(base.Machine):
    def __init__(self,p,header,device,records,profiles):
        words,raw,_=p;super().__init__(words,raw,bytes(0x870),bytes(0x800),bytes(1024));self.header=header;self.records=records;self.profiles=profiles;self.events=[];self.allocations=0;self.profile_index=0
        self.ranges.extend([(0x11d0,0x1320,False),(0x1320,0x2394,True),(REQUEST,REQUEST+132,True),(RECORDS,RECORDS+16*0x208,True),(OUTPUT,OUTPUT+0x440,True),(ROOT,ROOT+0x400,True),(DEVICE_REF,DEVICE_REF+0x200,True),(DEST,DEST+0x440,True)])
        for i,b in enumerate(raw[0xa0+0x11d0:0xa0+0x1320]):self.mem[0x11d0+i]=b
        self.put(REQUEST,struct.pack('<I',DEST)+device);self.put(RECORDS,b'\xa5'*(16*0x208));self.put(OUTPUT,b'\xa5'*0x440);self.write(0x1320,0xa5a5a5a5,4)
        self.put(DEVICE_REF,b'dev.cnf\0');self.put(NETWORK_REF,b'net.cnf\0')
    def external(self,address):
        assert self.pending is None;self.calls.append(address);a,b,c,d=self.r[4:8];self.r[2]=0
        if address==0x11ac:
            assert a==REQUEST+4 and b<3;value=self.header[b];self.events.append([1,b,a,value]);self.r[2]=value
        elif address==0x104c:assert a==0x1320;self.write(a,0x12345678,4);self.events.append([2,a,0,0])
        elif address==0x1054:assert a==0x12345678;self.events.append([4,a,0,0])
        elif address==0x1020:
            assert a==1 and c==0;out=RECORDS if self.allocations==0 else OUTPUT
            if self.header[3]&(1<<self.allocations):out=0
            self.allocations+=1;self.events.append([3,b,out,0]);self.r[2]=out
        elif address==0x1028:self.events.append([7,a,0,0])
        elif address==0x111c:self.put(a,bytes(b))
        elif address==0x11b4:
            assert a==REQUEST+4 and b<3;offset=sum(self.header[:b])*0x208;size=self.header[b]*0x208;assert c==RECORDS+offset
            self.put(c,self.records[offset:offset+size]);self.events.append([5,b,c,self.header[b]]);self.r[2]=self.header[b]
        elif address==0:
            assert a==0x1b24 and b==REQUEST+4;row=self.profiles[self.profile_index];self.profile_index+=1;result,errors,has_attach,type,connect,has_interface,_,_=row
            self.events.append([6,a,b,c]);self.write(0x1b50,errors,4);self.write(0x1b3c,ROOT if has_interface else 0,4);self.write(ROOT,NODE,4)
            self.write(NODE+0x14,ATTACH if has_attach else 0,4);self.write(ATTACH,type,4);self.write(ATTACH+0x12e,connect,1);self.write(NODE+0xc,DEVICE_REF,4);self.write(NODE+0x10,NETWORK_REF,4);self.r[2]=result
        elif address==0x8b0:assert a==OUTPUT and b==DEST and c==0x440 and d==0;self.events.append([8,a,b,c]);self.put(DEST,bytes(self.read(a+i,1)for i in range(c)))
        elif address==0x1114:self.r[2]=4 if 48<=a<=57 else 0
        elif address==0x1144:
            assert b==0 and c==10;text=self.cstring(a);n=0
            for value in text:
                if not 48<=value<=57:break
                n=n*10+value-48
            assert n<=0x7fffffff;self.r[2]=n
        elif address in (0x1134,0x1124):
            left,right=self.cstring(a),self.cstring(b)
            if address==0x1134:left,right=left[:c],right[:c]
            self.r[2]=0 if left==right else 1 if left>right else 0xffffffff
        elif address==0x113c:
            assert b;src=self.cstring(b);self.put(a,src[:c].ljust(c,b'\0'));self.r[2]=a
        elif address==0x10f0:
            if a==0x11f0:kind=1;arg1=arg2=0
            else:
                text=self.cstring(a)
                if text.startswith(b'sceNetCnfGetCount'):kind=2;arg1=b;arg2=c
                elif text==b'AllocSysMemory failed\n':kind=3;arg1=arg2=0
                elif text.startswith(b'ezList length limit'):kind=4;arg1=b;arg2=0
                else:raise ValueError(text)
            self.events.append([9,kind,arg1,arg2])
        else:raise ValueError(f'Undeclared EZ service {address:x}')
        self.r[0]=0
def execute(header,device,records,profiles,p):
    m=Machine(p,header,device,records,profiles);m.r[4]=REQUEST;returned=m.call(0x1c0)&0xffffffff;assert len(m.events)<=128
    result=struct.pack('<4I',0,returned,len(m.events),m.read(0x1320,4))
    result+=bytes(m.read(RECORDS+i,1)for i in range(16*0x208))+bytes(m.read(OUTPUT+i,1)for i in range(0x440))
    result+=b''.join(struct.pack('<4I',*e)for e in m.events)+bytes(16*(128-len(m.events)));assert len(result)==11472;return result,m
