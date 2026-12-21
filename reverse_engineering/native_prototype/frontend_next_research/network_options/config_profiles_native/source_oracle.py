from pathlib import Path
import hashlib,importlib.util,json,struct
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('profile_path_oracle',HERE.parent/'config_files_native/path_oracle.py');base=importlib.util.module_from_spec(spec);spec.loader.exec_module(base)
NAME=0x541000;OUT=0x542000;SCRATCH=0xb060
def program():
    words,raw,pins=base.program();source=base.base.base.base.SOURCE;ev=json.loads((source/'source_evidence.json').read_text())
    for address in (0x19ac,0x1b64,0x1b18,0x2110):
        path=source/'source'/f'netcnf_{address:08x}.bin';data=path.read_bytes();row=next(r for r in ev['functions'] if r['module']=='NETCNF' and r['address']==address)
        assert row['contiguous_listing_complete'] and len(data)==row['bytes'] and hashlib.sha256(data).hexdigest()==row['sha256'] and data==raw[0xa0+address:0xa0+address+len(data)]
        words.update(zip(range(address,address+len(data),4),struct.unpack('<'+str(len(data)//4)+'I',data)));pins[str(path)]=hashlib.sha256(data).hexdigest()
    return words,raw,pins
class Machine(base.Machine):
    def __init__(self,p,text):
        words,raw,_=p;super().__init__(words,raw,bytes(0x870),bytes(0x800),bytes(4096),text)
        self.ranges.append((SCRATCH,SCRATCH+4096,True));self.put(SCRATCH,b'\xa5'*4096)
    def instruction(self,pc,delay=False):
        if pc!=0x1b64:return super().instruction(pc,delay)
        # The inherited count-only runner deliberately rejects other outputs
        # and ordinals at this entry. Execute its actual ADDU v0,a2,zero here;
        # this checkpoint owns all output spans and tests every field ordinal.
        assert self.words[pc]==0x00c01021
        self.steps+=1;self.visited.add(pc);value=self.r[6]
        if self.pending:self.r[self.pending[0]]=self.pending[1]&0xffffffff
        self.pending=None;self.r[2]=value;self.r[0]=0;return pc+4
    def external(self,address):
        if address not in (0x91cc,0x91a4,0x91d4):return super().external(address)
        assert self.pending is None;self.calls.append(address);a,b,c=self.r[4:7]
        if address==0x91cc:
            left=self.cstring(a)[:c];right=self.cstring(b)[:c];self.r[2]=0 if left==right else 1 if left>right else 0xffffffff
        elif address==0x91a4:self.put(a+len(self.cstring(a)),self.cstring(b)+b'\0');self.r[2]=a
        else:
            assert b==0 and c==10;text=self.cstring(a);at=0
            while at<len(text) and text[at]in b' \t\r\n\v\f':at+=1
            sign=1
            if at<len(text) and text[at]in b'+-':sign=-1 if text[at]==45 else 1;at+=1
            value=0
            while at<len(text) and 48<=text[at]<=57:value=value*10+text[at]-48;at+=1
            value*=sign;assert -2147483648<=value<=2147483647;self.r[2]=value&0xffffffff
        self.r[0]=0
def execute(header,text,p):
    m=Machine(p,text);kind,argument=header
    if kind==0:m.r[4]=NAME;entry=0x19ac
    elif kind==1:m.r[4:7]=[OUT,NAME,argument];entry=0x1b64
    elif kind==2:m.r[4]=NAME;entry=0x1b18
    else:m.r[4:6]=[argument,NAME];entry=0x2110
    returned=m.call(entry)&0xffffffff
    output=struct.pack('<2I',0,returned)+bytes(m.read(NAME+i,1)for i in range(4096))+bytes(m.read(OUT+i,1)for i in range(4096))+bytes(m.read(SCRATCH+i,1)for i in range(4096))
    return output,m
