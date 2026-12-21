"""Original NETCNF generic field parser (54b0), attachment defaults (52d0) and log-flag parser (4cbc).

Composes the sealed allocator/integer/quoted/storage oracles. strcmp and printf are
declared library fixtures; every printf is recorded as an ordered event with its
integer arguments. This is bounded instruction execution, not PS2 runtime observation.
"""
from pathlib import Path
import hashlib,importlib.util,json,struct,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('storage_oracle',HERE.parent/'config_value_storage_native/source_oracle.py');base=importlib.util.module_from_spec(spec);spec.loader.exec_module(base)
MASK=0xffffffff;ENV=base.base.base.ENV;ARENA=base.base.base.ARENA;TOKEN=base.base.base.TOKEN
AUTHORED=0x540000;AUTHORED_BYTES=0x400;MODULE_LO=0x9400;MODULE_HI=0xaa00
TABLES={0:0xa5a0,1:0xa5f4,2:0xa978,3:AUTHORED}
PRINTF={b'netcnf: "%s" line %d: ':(1,2),b'invalid digit (%s)':(2,1),b'\n':(3,0),b'invalid quote (%s)':(4,1),b'invalid escape (%s)':(5,1),
        b'missing hexa-decimal(%s)':(6,1),b'invalid extra chars (%s)':(7,1),b'ac=%d':(8,1),b'netcnf: internal load err (%d, type=%c)\n':(9,2)}
class Stop(Exception):pass
def program():
    words,raw,pins=base.program();evidence=json.loads((base.base.base.SOURCE/'source_evidence.json').read_text())
    for address in (0x54b0,0x52d0,0x4cbc):
        source=base.base.base.SOURCE/'source'/f'netcnf_{address:08x}.bin';data=source.read_bytes();row=next(r for r in evidence['functions'] if r['module']=='NETCNF' and r['address']==address)
        assert row['contiguous_listing_complete'] and len(data)==row['bytes'] and hashlib.sha256(data).hexdigest()==row['sha256']
        assert data==raw[0xa0+address:0xa0+address+len(data)]
        words.update(zip(range(address,address+len(data),4),struct.unpack('<'+str(len(data)//4)+'I',data)));pins[str(source)]=hashlib.sha256(data).hexdigest()
    tables=base.base.base.SOURCE/'grammar_tables.json';pins[str(tables)]=hashlib.sha256(tables.read_bytes()).hexdigest()
    return words,raw,pins
def module_window(raw):return raw[0xa0+MODULE_LO:0xa0+MODULE_HI]
class Machine(base.Machine):
    def __init__(self,words,raw,environment,arena,authored):
        super().__init__(words,raw,environment,arena,b'\0'*1028)
        # The original grammar tables are module data, never written by these routines.
        self.ranges=[r for r in self.ranges if r!=(0xa560,0xc880,True)]
        self.ranges.extend([(0xa500,MODULE_HI,False),(AUTHORED,AUTHORED+AUTHORED_BYTES,False)])
        for i,b in enumerate(raw[0xa0+0xa500:0xa0+MODULE_HI]):self.mem[0xa500+i]=b
        assert len(authored)==AUTHORED_BYTES
        for i,b in enumerate(authored):self.mem[AUTHORED+i]=b
        self.events=[]
    def instruction(self,pc,delay=False):
        w=self.words[pc];op=w>>26
        if op in (35,41,43):
            address=(self.r[(w>>21)&31]+base.base.base.base.core.signed(w,16))&MASK
            if address%(2 if op==41 else 4):raise ValueError(f'Unaligned access {pc:x}: {address:x}')
        if op not in (37,41):return super().instruction(pc,delay)
        self.steps+=1;self.visited.add(pc);rs=(w>>21)&31;rt=(w>>16)&31
        address=(self.r[rs]+base.base.base.base.core.signed(w,16))&MASK
        if address%2:raise ValueError(f'Unaligned halfword {pc:x}: {address:x}')
        pending=None
        if op==37:pending=(rt,self.read(address,2))
        else:self.write(address,self.r[rt]&0xffff,2)
        if self.pending:self.r[self.pending[0]]=self.pending[1]&MASK
        self.pending=pending;self.r[0]=0
        return pc+4
    def external(self,address):
        if address not in (0x91b4,0x9294):return super().external(address)
        assert self.pending is None;self.calls.append(address)
        if address==0x91b4:
            left,right=self.cstring(self.r[4]),self.cstring(self.r[5]);self.r[2]=0 if left==right else 1 if left>right else MASK
        else:
            text=self.cstring(self.r[4]);kind,count=PRINTF[text];self.events.append([kind]+list(self.r[5:5+count])+[0]*(3-count));self.r[2]=MASK
        self.r[0]=0
def execute(header,environment,arena,authored,program):
    words,raw,_=program;m=Machine(words,raw,environment,arena,authored)
    kind,table,obj,queue,count,tokens,flags,_=header
    m.write(TOKEN,0xc001d00d,4)
    if kind==0:m.r[4:8]=[ENV,TABLES[table],obj,queue];entry=0x54b0
    elif kind==1:m.r[4]=obj;entry=0x52d0
    else:m.r[4:8]=[ENV,count,tokens,TOKEN];entry=0x4cbc
    returned=m.call(entry)&MASK
    if kind==1:returned=0
    events=m.events[:8];assert len(m.events)<=8
    result=struct.pack('<8I',0,returned,len(m.events),m.read(TOKEN,4),m.class_count,m.class_digest,0,0)
    result+=b''.join(struct.pack('<4I',*e) for e in events)+b'\0'*(16*(8-len(events)))
    result+=bytes(m.read(ENV+i,1) for i in range(0x870))+bytes(m.read(ARENA+i,1) for i in range(0x800))
    assert len(result)==4368
    return result,m
