"""Original worker continuations after externally requested command14 stop.

The fixture writes the two words written by original0x408 at selected blocking
API boundaries. Actual worker instructions must reach/clear its stop flag.
DMA admission/completion and CD results are controlled, not native services.
"""
import csv,hashlib,json,struct
from pathlib import Path
from test_waveform_contract import IOP,Yield,sha
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[2]
def program():
    evidence=json.loads((HERE/'source/evidence.json').read_text());p={};records=[]
    source=ROOT/'extracted/MODULES2/SNDDRV.IRX'
    assert sha(source)=='5e0c4b405af26c8dff2a249515037ac87d80bbaad38a88431b74ceea47ddf330';driver=source.read_bytes()
    instruction_file=ROOT/'native_prototype/frontend_iteration5/audio_source/decompiled/instructions.tsv'
    instructions={int(r['address'],16):bytes.fromhex(r['bytes'])for r in csv.DictReader(instruction_file.open(),delimiter='\t')}
    out=HERE/'waveform_source'
    for a,end in((0x614,0xbb0),(0xc90,0xe34),(0xe34,0xf8c)):
        r=next(r for r in evidence['functions']if r['module']=='SNDDRV'and int(r['address'],16)==a)
        path=HERE/'source'/(r['stem']+'.original.bin');assert sha(path)==r['original_sha256']
        raw=driver[0xa0+a:0xa0+end];assert raw.startswith(path.read_bytes())
        # Ghidra's discontiguous body byte count omits gaps. Nested calls require
        # the full address extent through jr ra + delay slot, not that count.
        checked=0
        for pc in range(a,end,4):
            if pc in instructions:assert instructions[pc]==raw[pc-a:pc-a+4];checked+=1
        target=out/f'stop_full_{a:08x}.bin';target.write_bytes(raw)
        records.append(dict(address=a,end=end,sha256=sha(target),bytes=len(raw),checked_words=checked,previous_body_count=r['bytes']))
        p.update(zip(range(a,a+len(raw),4),struct.unpack('<%dI'%(len(raw)//4),raw)))
    (out/'stop_full_evidence.json').write_text(json.dumps(dict(input_sha256=sha(source),functions=records),indent=2)+'\n')
    return p
def case(name,p):
    key=name.removesuffix('_pending')
    state=7 if key.startswith('refill')or key=='sleeping_pending_left'else 3
    m=IOP(0x614,p);m.r[28]=0x191f0;events=[];requested=False;acked=False;current_half=-1;pending_used=False
    for a,v in[(0x11208,0x2d),(0x1120c,0x2f),(0x11220,state),(0x11224,0),(0x11228,0),
              (0x11248,0x300000),(0x1124c,0x320000),(0x11250,0x50000),(0x11254,0x70000),(0x11258,0),
              (0x1125c,1 if name=='sleeping_pending_left'else 0),(0x11260,0x3fff)]:m.store(a,4,v)
    original_store=m.store
    def observed_store(a,n,v):
        nonlocal acked
        original_store(a,n,v)
        if(a&0xffffffff)==0x1122c and n==4 and v==0 and requested:
            acked=True;events.append(['worker_ack'])
    m.store=observed_store
    def request():
        nonlocal requested
        if not requested:
            requested=True;events.append(['stop_request']);m.store(0x11220,4,6);m.store(0x1122c,4,1)
    if key in('before_wake','sleeping_pending_left'):request()
    def api(t):
        nonlocal current_half,pending_used
        if t==0x8e9c:
            if acked:raise Yield()
            caller=m.r[31]-8
            kind={0x64c:'main',0x804:'dma0',0x870:'dma1'}[caller]
            events.append(['wait_vblank_end',kind])
            if key=='wait_'+kind or key=='wait_after_right'+str(current_half):request()
            m.r[2]=0
        elif t==0x8d24:m.r[2]=0 # Original cache-maintenance call; no modeled cache.
        elif t==0xbb0:
            half=m.r[4];events.append(['read',half])
            if key in('read'+str(half),'refill','refill_error','read0_error'):request()
            m.r[2]=(-1 if name in('refill_error','read0_error')else 0)&((1<<64)-1)
        elif t==0x8ef8:
            source,dest,size=m.r[6],m.r[7],m.load(m.r[29]+16,4)
            assert m.r[4:6]==[1,0] and size==0x10000
            if source in(0x300000,0x320000):current_half=(source-0x300000)//0x20000
            events.append(['dma_submit',source,dest,size])
            if key=='left'+str(current_half)and source in(0x300000,0x320000):request()
            if key=='right'+str(current_half)and source in(0x310000,0x330000):request()
            m.r[2]=0
        elif t==0x8f00:
            assert m.r[4]==1;ready=1
            if key=='wait_dma'+str(current_half)and not pending_used:ready=0;pending_used=True
            if name.endswith('_pending')and requested:ready=0
            events.append(['dma_status',ready]);m.r[2]=ready
        elif t==0x8ee8:events.append(['nax']);m.r[2]=0x60000
        elif t==0x8ef0:events.append(['attr',m.r[4],m.r[5]]);m.r[2]=0
        elif t==0x8ed8:events.append(['switch',m.r[4],m.r[5]]);m.r[2]=0
        elif t==0x1528:events.append(['close',m.r[4]]);m.r[2]=0
        elif t in(0x8ee0,0x8ec8):raise AssertionError(('KON setup after stop',hex(t)))
        else:raise AssertionError(hex(t))
    m.api=api
    try:m.run()
    except Yield:pass
    assert requested and acked and m.load(0x11220,4)==6 and m.load(0x1122c,4)==0,(name,events,m.load(0x11220,4),m.load(0x1122c,4))
    reads=[e[1]for e in events if e[0]=='read'];dma=[e for e in events if e[0]=='dma_submit']
    if key in('before_wake','sleeping_pending_left'):assert not reads and not dma
    elif key in('read0','read1','left0','wait_dma0','right0','wait_after_right0'):
        wanted=[0x300000]if name.endswith('_pending')else[0x300000,0x310000]
        assert reads==[0,1]and [e[1]for e in dma]==wanted,(name,events)
    elif key in('left1','wait_dma1','right1','wait_after_right1'):
        wanted=[0x300000,0x310000,0x320000]+([]if name.endswith('_pending')else[0x330000])
        assert reads==[0,1]and [e[1]for e in dma]==wanted,(name,events)
    elif key=='refill':assert reads==[0]and[e[1]for e in dma]==[0x300000]
    elif key=='read0_error':assert reads==[0]and not dma and ['close',0]in events
    elif key=='refill_error':assert reads==[0]and not dma and ['switch',0x1601,0xc00000]in events
    if key not in('read0_error','refill_error'):assert not any(e[0]in('attr','switch','close')for e in events)
    if key in('refill','sleeping_pending_left')or name.endswith('_pending'):assert m.load(0x1125c,4)==1 # Stop acknowledgement does not drain pending right.
    return dict(case=name,events=events,transfer_phase=m.load(0x1125c,4),descriptor=m.load(0x11258,4),instructions=m.steps)
def main():
    p=program();names=['before_wake','read0','read1','left0','wait_dma0','left1','wait_dma1','refill','sleeping_pending_left','read0_error','refill_error',
                     'read0_pending','read1_pending','left0_pending','left1_pending','wait_dma0_pending','wait_dma1_pending',
                     'right0','right1','wait_after_right0','wait_after_right1'];rows=[case(name,p)for name in names]
    report=dict(status='passed',cases=len(rows),instructions=sum(r['instructions']for r in rows),mismatches=0,traces=rows,
                inputs={x.name:sha(x)for x in(HERE/'test_stop_handshake.py',HERE/'test_waveform_contract.py',HERE/'source/evidence.json')},
                limits=['Stop-word injection represents external command14 scheduling at a controlled boundary; no actual PS2 concurrent threads run.',
                        'Native cleanup joins alone are not worker loop-top acknowledgment; DMA/file calls are controlled outcomes.'])
    out=HERE/'host';(out/'stop_handshake_verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:report[k]for k in('status','cases','instructions','mismatches')}))
if __name__=='__main__':main()
