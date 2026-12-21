"""Execute original IOP read/EOF/volume leaves with controlled CD/library calls.

No native stream worker or decoder is supplied by this test.
"""
import itertools,json,struct
from pathlib import Path
from test_controller import VM,MASK,signed,sha
HERE=Path(__file__).resolve().parent;SOURCE=HERE/'source'
def program(address):
    proof=json.loads((SOURCE/'evidence.json').read_text());r=next(r for r in proof['functions']if r['module']=='SNDDRV'and int(r['address'],16)==address)
    path=SOURCE/(r['stem']+'.original.bin');assert sha(path)==r['original_sha256'];raw=path.read_bytes()
    return dict(zip(range(address,address+len(raw),4),struct.unpack('<%dI'%(len(raw)//4),raw)))
def read_case(handle,size,position,failures,error_retries):
    m=VM(0x1134,program(0x1134));m.r[4]=handle&MASK;m.r[5]=0x300000;m.r[6]=0x20000;m.r[28]=0x191f0
    m.store(0x11208,4,0x2d);m.store(0x1120c,4,0x2f);m.store(0x9610,4,1000);m.store(0x9614,4,size);m.store(0x11230,4,1000+position)
    left=failures;errors=error_retries;events=[]
    def api(target):
        nonlocal left,errors
        if target==0x8f4c:
            events.append(['read',m.r[4],m.r[5],m.r[6],m.r[7]])
            m.r[2]=(-1 if left else 0)&MASK;left=max(0,left-1)
        elif target==0x8f54:assert m.r[4]==0;events.append(['sync']);m.r[2]=0
        elif target==0x8f5c:m.r[2]=1 if errors else 0;errors=max(0,errors-1)
        elif target==0x8ec8:events.append(['param',m.r[4],m.r[5]]);m.r[2]=0
        elif target==0x8e24:events.append(['delay',m.r[4]]);m.r[2]=0
        else:raise AssertionError(hex(target))
    m.api=api;m.run();result=signed(m.r[2],32);current=m.load(0x11230,4)
    if handle!=0:assert result==-1 and not events and current==1000+position
    elif position*2048>=size:assert result==0 and not events and current==1000+position
    else:
        assert current==1000+position+64
        wanted=0x20000 if (position+64)*2048<=size else size-(position+63)*2048
        assert result==wanted
        reads=[e for e in events if e[0]=='read'];assert len(reads)==1+failures+error_retries
        assert all(e==['read',1000+position,64,0x300000,1]for e in reads)
        params=[e for e in events if e[0]=='param']
        assert params==([['param',0x22d,0],['param',0x22f,0],['param',0x22d,0xeb3],['param',0x22f,0xeb3]]if failures else [])
        assert [e for e in events if e[0]=='delay']==[['delay',0x8235]]*failures
    return m.steps
def main():
    instructions=0;cases=0
    for values in itertools.product((-1,0,1),(0,131072,262144,3407872,7602176),(0,64,128,1664,3712),(0,1,3),(0,1)):
        instructions+=read_case(*values);cases+=1
    # Explicit non-chunk-aligned reads expose the source's unusual short result;
    # original battle assets are all aligned, so a native source should reject
    # incompatible metadata rather than read beyond its owned file to copy this.
    for size in(1,2048,32768,65536,131071):instructions+=read_case(0,size,0,0,0);cases+=1
    volumes=0
    for value in(0,1,0x1234,0x3fff,0x4000,0xffff,0x10000,0xffffffff):
        m=VM(0x530,program(0x530));m.r[4]=value;m.r[28]=0x191f0;m.store(0x11208,4,0x2d);m.store(0x1120c,4,0x2f);calls=[]
        def api(target):assert target==0x8ec8;calls.append((m.r[4],m.r[5]));m.r[2]=0
        m.api=api;m.run();instructions+=m.steps;volumes+=1
        assert calls==[(0x2d,value&65535),(0x12d,0),(0x2f,0),(0x12f,value&65535)]
    report=dict(status='passed',read_cases=cases,volume_cases=volumes,interpreted_instructions=instructions,mismatches=0,
                inputs={p.name:sha(p)for p in(HERE/'test_iop_read.py',HERE/'test_controller.py',SOURCE/'evidence.json')},
                scope='Original IOP leaves with controlled CD submission/completion and register calls; no native async IO, DMA, PCM or hardware execution.')
    out=HERE/'host';out.mkdir(exist_ok=True);(out/'iop_read_verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
