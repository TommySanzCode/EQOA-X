"""Execute original NETCNF arena, integer and tokenizer instruction spans."""
from pathlib import Path
import hashlib,importlib.util,json,struct
HERE=Path(__file__).resolve().parent;SOURCE=HERE.parent/'config_environments'
spec=importlib.util.spec_from_file_location('net_primitives',SOURCE/'test_primitives.py');base=importlib.util.module_from_spec(spec);spec.loader.exec_module(base)
MASK=0xffffffff;ENV=0x510000;ARENA=0x520000;TOKEN=0x530000;CALLBACK=0x7f0000
def program():
    raw=(SOURCE/'source/netcnf.original.irx').read_bytes();assert hashlib.sha256(raw).hexdigest()==base.core.MODULE_SHA
    evidence=json.loads((SOURCE/'source_evidence.json').read_text());words={};pins={}
    for address in (0x4650,0x4afc,0x6114):
        row=next(r for r in evidence['functions'] if r['module']=='NETCNF' and r['address']==address)
        p=SOURCE/'source'/f'netcnf_{address:08x}.bin';data=p.read_bytes()
        assert row['contiguous_listing_complete'] and len(data)==row['bytes'] and hashlib.sha256(data).hexdigest()==row['sha256']
        assert data==raw[0xa0+address:0xa0+address+len(data)]
        words.update(zip(range(address,address+len(data),4),struct.unpack('<'+str(len(data)//4)+'I',data)));pins[str(p)]=hashlib.sha256(data).hexdigest()
    pins[str(SOURCE/'source_evidence.json')]=hashlib.sha256((SOURCE/'source_evidence.json').read_bytes()).hexdigest()
    pins[str(SOURCE/'source/netcnf.original.irx')]=hashlib.sha256(raw).hexdigest()
    return words,raw,pins
class Machine(base.Machine):
    def __init__(self,words,raw,environment,arena,token):
        super().__init__(words,raw)
        # 6114 reserves 0x38 then stores a2 at sp+0x40 (incoming sp+8).
        # Model the caller-owned four argument home words explicitly.
        self.ranges.extend([(self.STACK,self.STACK+16,True),(0x9400,0xa500,False),(ENV,ENV+0x870,True),(ARENA,ARENA+0x800,True),(TOKEN,TOKEN+1028,True)])
        self.put(self.STACK,b'\xa5'*16)
        for i,b in enumerate(raw[0xa0+0x9400:0xa0+0xa500]):self.mem[0x9400+i]=b
        self.put(ENV,environment);self.put(ARENA,arena);self.put(TOKEN,token)
        self.lo=self.hi=0;self.diagnostics=0;self.class_count=0;self.class_digest=2166136261;self.statements=self.zeros=0
    def external(self,address):
        assert self.pending is None;self.calls.append(address)
        if address==0x9194:
            at,size=self.r[4:6];assert ARENA<=at<=at+size<=ARENA+0x800
            self.put(at,b'\0'*size);self.zeros+=1;self.r[2]=at
        elif address==0x9294:
            message=self.cstring(self.r[4]);kind=1 if message.startswith(b'netcnf: ') else 2 if message.startswith(b'invalid digit') else 3 if message in (b'\n',b'\r\n') else 0
            assert kind,(hex(self.r[4]),message);self.diagnostics=(self.diagnostics<<4)|kind;self.r[2]=MASK
        elif address==0x9184:
            value=self.r[4];self.class_count+=1;self.class_digest=((self.class_digest^value)*16777619)&MASK
            self.r[2]=8 if value in (9,10,11,12,13,32) else 0
        elif address==CALLBACK:
            assert self.r[4]==ENV;self.statements+=1;self.write(ENV+0x20,self.read(ENV+0x20,4)^0x40,4);self.r[2]=self.r[5]
        else:raise ValueError(f'Undeclared parser service {address:x}')
        self.r[0]=0
    def instruction(self,pc,delay=False):
        w=self.words[pc];op=w>>26;rs=(w>>21)&31;rt=(w>>16)&31;rd=(w>>11)&31;fn=w&63
        if op!=0 or fn not in (4,9,16,18,24,25,35,36,39,42):return super().instruction(pc,delay)
        self.steps+=1;self.visited.add(pc);r=self.r[:];write=None;branch=None
        if fn==4:write=(rd,r[rt]<<(r[rs]&31))
        elif fn==9:assert not delay;write=(rd,pc+8);branch=r[rs]
        elif fn==16:write=(rd,self.hi)
        elif fn==18:write=(rd,self.lo)
        elif fn in (24,25):
            product=base.core.signed(r[rs])*base.core.signed(r[rt]) if fn==24 else r[rs]*r[rt]
            self.lo=product&MASK;self.hi=(product>>32)&MASK
        elif fn==35:write=(rd,r[rs]-r[rt])
        elif fn==36:write=(rd,r[rs]&r[rt])
        elif fn==39:write=(rd,~(r[rs]|r[rt]))
        else:write=(rd,int(base.core.signed(r[rs])<base.core.signed(r[rt])))
        if self.pending:self.r[self.pending[0]]=self.pending[1]&MASK
        self.pending=None
        if write:self.r[write[0]]=write[1]&MASK
        self.r[0]=0
        if branch is not None:
            self.instruction(pc+4,True)
            if branch not in self.words:self.external(branch);return pc+8
            return branch
        return pc+4
def execute(header,environment,arena,token,program):
    words,raw,_=program;m=Machine(words,raw,environment,arena,token)
    kind,size,alignment,end,arg,initial,_,_=header
    m.write(TOKEN+1024,initial,4)
    if kind==0:m.r[4:7]=[ENV,size,alignment];entry=0x4650
    elif kind==1:m.r[4:7]=[ENV,TOKEN,TOKEN+1024];entry=0x4afc
    else:m.r[4:8]=[ENV,ENV+end,CALLBACK,arg];entry=0x6114
    returned=m.call(entry)&MASK
    result=struct.pack('<8I',0,returned,m.read(TOKEN+1024,4),m.diagnostics,m.class_count,m.class_digest,m.statements,m.zeros)
    result+=bytes(m.read(ENV+i,1) for i in range(0x870))+bytes(m.read(ARENA+i,1) for i in range(0x800))
    assert len(result)==4240
    return result,m
