"""Independent source-specialized row/register trace and SPU2-model PCM audit."""
from pathlib import Path
import json,struct,hashlib,re,wave
HERE=Path(__file__).resolve().parent;BASE=HERE.parent;ROOT=BASE.parents[1];OUT=HERE/'ui_music_results'
def clamp(x):return max(-32768,min(32767,x))
def sha(b):return hashlib.sha256(b).hexdigest()
def main():
    d=json.loads((BASE/'audio_source/xm_inventory.json').read_text());freq=struct.unpack('<768I',(BASE/'audio_source/linear_frequency.original.bin').read_bytes())
    samples=[x['samples'][0]for x in d['instruments']];events=[[[0]*5 for _ in range(9)]for _ in range(320)]
    for p in d['patterns']:
        for e in p['events']:events[p['index']*64+e['row']][e['channel']]=[e[k]for k in ['note','instrument','volume_column','effect','parameter']]
    trace=[];scheduled={};channels=[]
    def reset():return[{'instrument':0,'gate':False,'previous':False,'note':0,'period':0,'volume':0,'pan':0,'fade':0}for _ in range(9)]
    channels=reset();established=[False]*9
    for tick in range(1,3277):
        timer=(tick*250+62)//63;phase=(tick-1)%1601;resetting=phase==1600
        if resetting:channels=reset();tick_index=5;order=0;row=-1;changes=[[0]*6 for _ in range(9)]
        else:
            flat=phase//5;tick_index=phase%5;order=flat//64;row=flat%64;changes=[]
            for ch,c in enumerate(channels):
                note,instrument,volume,effect,param=events[flat][ch]
                if tick_index==0:
                    if note==97:c['gate']=False;c['previous']=True;c['volume']=0
                    else:
                        if note:c['fade']=32767;c['note']=note-1;c['gate']=True;c['previous']=False
                        if instrument:c['instrument']=instrument;c['volume']=samples[instrument-1]['volume'];c['pan']=samples[instrument-1]['pan']
                        if note and c['instrument']:
                            s=samples[c['instrument']-1];c['period']=7680-int(s['fine_tune']/2)-(c['note']+s['relative_note'])*64
                if tick_index==0 and 16<=volume<=80:c['volume']=volume-16
                if effect==8:c['pan']=param
                restart=bool(c['gate']and not c['previous']and c['instrument'])
                if restart:established[ch]=True
                if not established[ch]:changes.append([0]*6);c['previous']=c['gate'];continue
                p=c['pan'];p+=int((127-128)*(128-abs(p-128))/128)
                amp=((c['volume']*255)>>6)*c['fade']//32767
                l=((((255-p)*amp)>>8)*255)>>10;r=(((amp*p)>>8)*255)>>10
                period=c['period'];rate=freq[period%768]>>(period//768)
                product=(rate*4096)&0xffffffff;product=product if product<0x80000000 else product-0x100000000
                shifted=((product>>12)<<12)&0xffffffff;shifted=shifted if shifted<0x80000000 else shifted-0x100000000
                pitch=int(shifted/48000)&0xffff
                changes.append([1,int(restart),c['instrument'],pitch,(l&1023)*64,(r&1023)*64]);c['previous']=c['gate']
        loops=tick//1601;trace.extend([timer,tick,tick_index,order,row&0xffffffff,loops]);trace.extend(x for c in changes for x in c);scheduled[timer*480-1]=changes
    expected=struct.pack('<'+'I'*len(trace),*trace);actual=(OUT/'music_trace.u32').read_bytes();assert actual==expected,'tracker trace mismatch'
    # This part models the pinned hardware reference separately from tracker code.
    bank=(ROOT/'native_prototype/front_end_fidelity/media_work/splash_screen.samples.bin').read_bytes()
    gs=(BASE/'native/ui_audio_gaussian.hpp').read_text();gauss=[[int(x,16)for x in row]for row in re.findall(r'\{(-?0x\w+),(-?0x\w+),(-?0x\w+),(-?0x\w+)\}',gs)]
    banks=[bank[s['bank_offset']:s['bank_offset']+s['bytes']]for s in samples]
    voices=[{'active':False,'fifo':[0]*32,'left':0,'right':0,'pitch':0}for _ in range(9)]
    factors=[(0,0),(60,0),(115,-52),(98,-55),(122,-60)];pcm=[];loop_crossings=0
    for frame in range(48000*24):
        if frame in scheduled:
            for v,c in zip(voices,scheduled[frame]):
                if c[0]:
                    v['pitch'],v['left'],v['right']=c[3:]
                    if c[1]:v.update(active=True,instrument=c[2]-1,phase=1,env=0,frac=0,read=0,write=0,block=0,index=0,loop=0,decoded=None,h=[0,0])
        left=right=0
        for v in voices:
            if not v['active']:continue
            if v['write']-v['read']<=12:
                if v['decoded']is None:
                    block=banks[v['instrument']][v['block']*16:(v['block']+1)*16];assert len(block)==16
                    v['flags']=block[1]
                    if block[1]&4:v['loop']=v['block']
                    a,b=factors[block[0]>>4];shift=block[0]&15;decoded=[]
                    for byte in block[2:]:
                        for code in (byte&15,byte>>4):
                            code=code-16 if code>=8 else code
                            x=clamp((code*4096>>shift)+(a*v['h'][0]+b*v['h'][1]+32>>6));decoded.append(x);v['h']=[x,v['h'][0]]
                    v['decoded']=decoded
                for n in range(4):v['fifo'][(v['write']+n)%32]=v['decoded'][v['index']+n]
                v['write']+=4;v['index']+=4
                if v['index']==28:
                    v['index']=0;v['decoded']=None;v['block']+=1
                    if v['flags']&1:
                        if v['flags']&2:v['block']=v['loop'];loop_crossings+=1
                        else:v['active']=False;v['env']=0
            value=0
            if v['active']:
                value=sum(v['fifo'][(v['read']+n)%32]*gauss[(v['frac']&4080)//16][n]>>15 for n in range(4))
                if v['phase']==1:v['env']=min(32767,v['env']+14336);v['phase']=2 if v['env']==32767 else 1
                elif v['phase']==2:v['env']+=(-16384*v['env'])>>15;v['phase']=3 if v['env']<=2048 else 2
                elif v['phase']==3:v['env']=min(32767,v['env']+14336)
                value=value*v['env']>>15
                left+=value*(v['left']*2)>>15;right+=value*(v['right']*2)>>15
            v['frac']+=min(16383,v['pitch']);v['read']+=v['frac']//4096;v['frac']%=4096
        for x in (left,right):pcm.append(clamp(((clamp(x)*32766)>>15)*32767>>15)*32766>>15)
    expected=struct.pack('<'+'h'*len(pcm),*pcm);actual=b''.join((OUT/f'music_{name}8s.s16').read_bytes()for name in ['first','second','third']);assert actual==expected,'music PCM mismatch';assert loop_crossings>=2
    with wave.open(str(OUT/'original_splash_music_model_24s.wav'),'wb')as w:w.setnchannels(2);w.setsampwidth(2);w.setframerate(48000);w.writeframes(actual)
    result={'status':'passed','tracker_u32_fields':len(trace),'tracker_ticks':3276,'song_repeat_boundaries':2,'pcm_s16_samples':len(pcm),'adpcm_loop_crossings_in_pcm':loop_crossings,'trace_sha256':sha(struct.pack('<'+'I'*len(trace),*trace)),'pcm_sha256':sha(actual),'limits':['SPU2 reference model comparison, not PS2 hardware equivalence.','Original IOP timer phase/interthread ordering relative RPC is not measured; model uses100Hz boundaries on frame480.']}
    (OUT/'independent_music.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
if __name__=='__main__':main()
