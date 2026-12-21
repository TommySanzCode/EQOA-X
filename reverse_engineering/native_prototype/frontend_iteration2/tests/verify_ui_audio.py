"""Independent whole-bank and isolated-voice PCM audit. No game/target execution."""
from pathlib import Path
import hashlib,json,re,struct,wave
HERE=Path(__file__).resolve().parent;BASE=HERE.parent;ROOT=BASE.parents[1];OUT=HERE/'ui_audio_results'
def sha(b):return hashlib.sha256(b).hexdigest()
def clamp(x):return max(-32768,min(32767,x))
def f32(x):return struct.unpack('<f',struct.pack('<f',x))[0]
def decode(bank):
    history=[0,0];out=[];coefs=[(0,0),(60,0),(115,-52),(98,-55),(122,-60)]
    for off in range(0,len(bank),16):
        block=bank[off:off+16];a,b=coefs[block[0]>>4];shift=block[0]&15
        for byte in block[2:]:
            for code in (byte&15,byte>>4):
                code=code-16 if code>=8 else code
                v=clamp((code*4096>>shift)+(a*history[0]+b*history[1]+32>>6))
                out.append(v);history=[v,history[0]]
    return out
def voice(decoded,gain,table):
    # Independent predecode then4-word read scheduling; no C++ FIFO structure.
    phase=1;env=0;frac=0;read=0;loaded=0;out=[];last_nonzero=None
    for frame in range(48000):
        if phase and loaded-read<=12:
            loaded+=4
            if loaded==len(decoded):phase=0;env=0
        value=0
        if phase:
            gs=table[(frac&0xff0)//16]
            value=sum((decoded[read+i]*gs[i])>>15 for i in range(4))
            if phase==1:env=min(32767,env+14336);phase=2 if env==32767 else 1
            elif phase==2:env+=(-16384*env)>>15;phase=3 if env<=2048 else 2
            elif phase==3:env=min(32767,env+14336)
            value=(value*env)>>15;value=(value*(gain*2))>>15
            value=(clamp(value)*32766)>>15;value=(value*32767)>>15;value=(clamp(value)*32766)>>15
            frac+=940;read+=frac//4096;frac%=4096
        out.extend((value,value))
        if value:last_nonzero=frame
    return out,last_nonzero
def main():
    rows=[];count=0
    g=(BASE/'native/ui_audio_gaussian.hpp').read_text();table=[[int(x,16)for x in r]for r in re.findall(r'\{(-?0x\w+),(-?0x\w+),(-?0x\w+),(-?0x\w+)\}',g)];assert len(table)==256
    assets=json.loads((BASE/'audio_source/assets.json').read_text())
    for case in assets:
        bank=(ROOT/case['source']).read_bytes();assert sha(bank)==case['sha256'];samples=decode(bank);expected=struct.pack('<'+'h'*len(samples),*samples);actual=(OUT/f"decode_{case['id']}.s16").read_bytes();assert actual==expected,case['id'];count+=len(samples)
        gain=1.0 if case['id']==11 else f32(.35);gain=int(f32(f32(gain*1.0)*16383.0));mixed,last=voice(samples,gain,table);expected=struct.pack('<'+'h'*len(mixed),*mixed);actual=(OUT/f"mixed_{case['id']}.s16").read_bytes();assert actual==expected,case['id'];count+=len(mixed)
        with wave.open(str(OUT/f"effect_{case['id']}_spu2_model.wav"),'wb')as w:w.setnchannels(2);w.setsampwidth(2);w.setframerate(48000);w.writeframes(actual)
        rows.append({'id':case['id'],'decoded_samples':len(samples),'decoded_sha256':sha(struct.pack('<'+'h'*len(samples),*samples)),'mixed_stereo_frames':48000,'mixed_sha256':sha(actual),'last_nonzero_frame':last,'integer_voice_gain':gain})
    report={'status':'passed','exact_s16_comparisons':count,'results':rows,'limits':['Independent Python comparison validates the explicit pinned reference model, not PS2 hardware parity.','Per-source initial zero block and final flag1 included; native nominal pitch940 is used.']}
    (OUT/'independent_pcm.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({'status':'passed','exact_s16_comparisons':count}))
if __name__=='__main__':main()
