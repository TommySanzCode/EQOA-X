"""Original IOP ordered batch dispatch and final status construction."""
import itertools,json,struct
from pathlib import Path
from test_transport import HERE,SOURCE,programs,IOP,MASK,sha
class DispatchIOP(IOP):
    def plain(self,w):
        if w>>26==0xe:
            self.steps+=1;self.r[(w>>16)&31]=self.r[(w>>21)&31]^(w&65535);self.r[0]=0
        else:super().plain(w)
def run_case(program,commands,open_result,masks,transfer_busy):
    m=DispatchIOP(0x1c5c,program);m.r[4]=0x80f0;m.r[5]=0x300000;m.r[28]=0x191f0
    raw=(SOURCE/'snddrv_rodata_000091a0.bin').read_bytes()
    for i,n in enumerate(raw):m.store(0x91a0+i,1,n)
    m.store(0x300000,4,len(commands));off=4
    for command,args in commands:
        for n in[command,len(args),*args]:m.store(0x300000+off,4,n);off+=4
    m.store(0x11258,4,-1);calls=[];sample_calls=[]
    for i in range(8):m.store(0x9634+i*0xd60,4,0x100+i);m.store(0x9638+i*0xd60,4,0x200+i)
    def api(t):
        if t==0x2a0:
            calls.append((13,m.string(m.r[4]),m.r[5]));m.store(0x11258,4,open_result);m.r[2]=(0 if open_result>=0 else -1)&MASK
        elif t==0x408:calls.append((14,));m.store(0x11258,4,-1);m.r[2]=0
        elif t==0x530:calls.append((15,m.r[4]));m.r[2]=0
        elif t in(0x2a38,0x2dbc,0x3104,0x3460):
            count=7 if t in(0x2a38,0x3104)else 4
            args=[m.r[4+i]&0xffffffff if i<4 else m.load(m.r[29]+16+(i-4)*4,4)for i in range(count)]
            calls.append(({0x2a38:2,0x2dbc:6,0x3104:8,0x3460:10}[t],*args));m.r[2]=0
        elif t==0x8f00:assert m.r[4:6]==[0,0];calls.append(('status_begin',));m.r[2]=transfer_busy
        elif t==0x8ed0:
            selector=m.r[4];core=selector&1;voice=(selector&0x3e)>>1
            assert selector==(0x500|core|(voice<<1));sample_calls.append((core,voice));m.r[2]=0x1234 if masks[core]&(1<<voice)else 0
        else:raise AssertionError(hex(t))
    m.api=api;end=m.run();assert end&0xffffffff==0xfffffffc,hex(end)
    expected=[];fd=-1
    for c,args in commands:
        if c==13:expected.append((13,struct.pack('<8I',*args[:8]).split(b'\0')[0].decode(),args[8]));fd=open_result
        elif c==14:expected.append((14,));fd=-1
        elif c==15:expected.append((15,args[0]))
        elif c!=3:expected.append((c,*args))
    assert calls==expected+[('status_begin',)],(commands,calls,expected)
    assert sample_calls==[(c,v)for v in range(24)for c in range(2)]
    words=[m.load(0x10140+i*4,4)for i in range(24)]
    assert words[:7]==[0x11298,int(transfer_busy==0),0x21298,0x19000,masks[0]&0xffffff,masks[1]&0xffffff,int(fd>=0)]
    assert words[8:]==sum(([0x100+i,0x200+i]for i in range(8)),[])
    return m.steps,calls,words
def main():
    p=programs()['IOP'];payload=list(struct.unpack('<8I',b'bgm\\battle01.bgm\0'.ljust(32,b'\0')))+[0x30000]
    batches=[[],[(3,[])],[(3,[]),(13,payload)],[(13,payload),(3,[]),(15,[6143])],[(13,payload),(3,[]),(14,[])],
        [(2,list(range(7))),(6,list(range(4))),(13,payload)],[(8,list(range(7))),(10,list(range(4))),(13,payload),(15,[6143]),(3,[])]]
    n=steps=0;examples=[]
    for batch,opened,masks,busy in itertools.product(batches,(-1,0),((0,0),(0x123456,0xc00000),(0xffffff,0xffffff)),(0,1)):
        ins,calls,status=run_case(p,batch,opened,masks,busy);n+=1;steps+=ins
        if masks==(0x123456,0xc00000)and busy==0:examples.append(dict(batch=batch,opened=opened,calls=calls,status=status))
    report=dict(status='passed',cases=n,instructions=steps,mismatches=0,examples=examples,
        inputs={p.name:sha(p)for p in(HERE/'test_dispatch.py',SOURCE/'evidence.json')},
        limits=['Ordered dispatcher and complete status-building instructions execute; command services and48ENVX samples are controlled fixtures.',
                'No command3 handler exists; all batches construct response after every command returns. No native audio or IOP threads run.'])
    (HERE/'host/dispatch_verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:report[k]for k in('status','cases','instructions','mismatches')}))
if __name__=='__main__':main()
