"""Original NETCNF parser callbacks (5c4c NET_CNF, 5dd0 ATTACH_CNF, 5ff8 DIAL_CNF) with their
statement helpers (4e7c interface, 4f68 nameserver, 505c route) and the address path
(4c28 -> 8c4 -> 8390 dotted-address parser).

Composes the sealed grammar oracle. strcmp/strncmp/printf/ctype/memset/memcpy are declared
library fixtures; every printf is an ordered event with its integer arguments. Bounded
instruction execution only, not PS2 runtime observation.
"""
from pathlib import Path
import hashlib,importlib.util,json,struct,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('grammar_oracle',HERE.parent/'config_grammar_native/source_oracle.py');base=importlib.util.module_from_spec(spec);spec.loader.exec_module(base)
MASK=0xffffffff;ENV=base.ENV;ARENA=base.ARENA;SOURCE=base.base.base.base.SOURCE
PRINTF=dict(base.PRINTF);PRINTF[b'obsoleted keyword (%s)']=(10,1);PRINTF[b'sceNetCnfName2Address(%s) -> %d\n']=(11,2)
def program():
    words,raw,pins=base.program();evidence=json.loads((SOURCE/'source_evidence.json').read_text());extra=json.loads((SOURCE/'source_evidence_03.json').read_text())
    pins[str(SOURCE/'source_evidence_03.json')]=hashlib.sha256((SOURCE/'source_evidence_03.json').read_bytes()).hexdigest()
    for address,table in ((0x5c4c,evidence),(0x5dd0,evidence),(0x5ff8,evidence),(0x4e7c,evidence),(0x4f68,evidence),(0x505c,evidence),(0x4c28,extra),(0x8c4,extra),(0x8390,extra)):
        source=SOURCE/'source'/f'netcnf_{address:08x}.bin';data=source.read_bytes();row=next(r for r in table['functions'] if r['module']=='NETCNF' and r['address']==address)
        assert row['contiguous_listing_complete'] and len(data)==row['bytes'] and hashlib.sha256(data).hexdigest()==row['sha256']
        assert data==raw[0xa0+address:0xa0+address+len(data)]
        words.update(zip(range(address,address+len(data),4),struct.unpack('<'+str(len(data)//4)+'I',data)));pins[str(source)]=hashlib.sha256(data).hexdigest()
    return words,raw,pins
class Machine(base.Machine):
    def __init__(self,words,raw,environment,arena):
        super().__init__(words,raw,environment,arena,b'\0'*base.AUTHORED_BYTES)
    def instruction(self,pc,delay=False):
        w=self.words[pc]
        if w>>26!=1 or (w>>16)&31!=1:return super().instruction(pc,delay)
        # bgez: the original 4c28 tests the address-record result sign.
        assert not delay;self.steps+=1;self.visited.add(pc)
        take=base.base.base.base.base.core.signed(self.r[(w>>21)&31])>=0
        if self.pending:self.r[self.pending[0]]=self.pending[1]&MASK
        self.pending=None;self.r[0]=0;self.instruction(pc+4,True)
        return pc+4+base.base.base.base.base.core.signed(w,16)*4 if take else pc+8
    def external(self,address):
        if address not in (0x91cc,0x9294):return super().external(address)
        assert self.pending is None;self.calls.append(address)
        if address==0x91cc:
            n=self.r[6];left,right=self.cstring(self.r[4])[:n],self.cstring(self.r[5])[:n];self.r[2]=0 if left==right else 1 if left>right else MASK
        else:
            text=self.cstring(self.r[4]);kind,count=PRINTF[text];self.events.append([kind]+list(self.r[5:5+count])+[0]*(3-count));self.r[2]=MASK
        self.r[0]=0
def execute(header,environment,arena,program):
    words,raw,_=program;m=Machine(words,raw,environment,arena)
    kind,_,obj,count,name,out,_,_=header
    if kind==0:m.r[4]=ENV;entry=0x5c4c
    elif kind==1:m.r[4:6]=[ENV,obj];entry=0x5dd0
    elif kind==2:m.r[4:6]=[ENV,obj];entry=0x5ff8
    else:m.r[4:7]=[ENV,name,out];entry=0x4c28
    returned=m.call(entry)&MASK
    events=m.events[:8];assert len(m.events)<=8
    result=struct.pack('<8I',0,returned,len(m.events),0,m.class_count,m.class_digest,0,0)
    result+=b''.join(struct.pack('<4I',*e) for e in events)+b'\0'*(16*(8-len(events)))
    result+=bytes(m.read(ENV+i,1) for i in range(0x870))+bytes(m.read(ARENA+i,1) for i in range(0x800))
    assert len(result)==4368
    return result,m
