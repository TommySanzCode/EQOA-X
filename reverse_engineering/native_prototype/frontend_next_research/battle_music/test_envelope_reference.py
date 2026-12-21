"""Compile pinned PCSX2 ADSR methods with a zero-register test type, no PCM."""
import hashlib,json,os,subprocess
from pathlib import Path
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[2]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    ref=ROOT/'native_prototype/frontend_iteration5/audio_source/reference/ADSR.cpp'
    assert sha(ref)=='faea787bf4f132aeb111ac646b0ae4da898e160b602c3e3ae0e9f779d1b86ef9'
    text=ref.read_text();methods=text[text.index('static constexpr s32 ADSR_MAX_VOL'):text.index('void V_VolumeSlide::RegSet')]
    out=HERE/'host/envelope_reference';out.mkdir(parents=True,exist_ok=True)
    header=r'''// Adapted PCSX2 test wrapper; GPL-3.0-or-later. No audio output.
// Reference methods below: Copyright2002-2026 PCSX2 Dev Team.
#include <algorithm>
#include <array>
#include <cassert>
#include <climits>
#include <cstdint>
#include <iostream>
using s32=std::int32_t;using s16=std::int16_t;using u32=std::uint32_t;
#define pxAssume(x) assert(x)
struct V_ADSR {
 enum{PHASE_STOPPED,PHASE_ATTACK,PHASE_DECAY,PHASE_SUSTAIN,PHASE_RELEASE};
 struct Cache{bool Decr=false,Exp=false;int Shift=0,Step=0,Target=0;};
 std::array<Cache,5>CachedPhases{};
 // All decoded fields come from the recovered original ADSR1=ADSR2=0.
 int AttackMode=0,AttackShift=0,AttackStep=0,DecayShift=0,SustainLevel=0;
 int SustainDir=0,SustainMode=0,SustainShift=0,SustainStep=0,ReleaseMode=0,ReleaseShift=0;
 int Phase=0,Value=0;u32 Counter=0;
 void UpdateCache();bool Calculate(int);void Attack();void Release();
};
'''
    test=r'''
int main(){unsigned checks=0;
 for(int phase=1;phase<=4;++phase)for(int level=0;level<=32767;++level){
  V_ADSR a;a.UpdateCache();a.Phase=phase;a.Value=level;
  bool live=a.Calculate(46);int want=level,next=phase;
  if(phase==1){want=std::min(32767,level+14336);if(want>=32767)next=2;}
  if(phase==2){want=level+int((std::int64_t(-16384)*level)>>15);if(want<=2048)next=3;}
  if(phase==3)want=std::min(32767,level+14336);
  if(phase==4){want=std::max(0,level-16384);if(want==0)next=5;}
  assert(a.Value==want&&a.Phase==next&&live==(next<=4));++checks;
 }
 for(int value=1;value<=32767;++value){V_ADSR a;a.UpdateCache();a.Phase=3;a.Value=value;
  a.Release();assert(a.Phase==4&&a.Value==value);unsigned samples=0;
  while(a.Calculate(46)){++samples;assert(samples<=1);}++samples;
  assert(samples==unsigned(value<=16384?1:2));++checks;
 }
 V_ADSR a;a.UpdateCache();a.Attack();int wanted[]={14336,28672,32767,16383,8191,4095,2047,16383,30719,32767};
 for(int n:wanted){assert(a.Calculate(46));assert(a.Value==n);++checks;}
 std::cout<<checks<<" checks\n";
}
'''
    source=out/'check.cpp';source.write_text(header+methods+test)
    compiler=Path('C:/msys64/mingw64/bin/g++.exe');env=dict(os.environ);env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    # C++20 defines the signed shift behavior used by the pinned reference.
    args=[str(compiler),'-std=c++20','-O2','-Wall','-Wextra','-Werror','-Wno-unused-parameter',str(source),'-o',str(out/'check.exe')]
    r=subprocess.run(args,env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT);(out/'compile.log').write_text(r.stdout);r.check_returncode()
    r=subprocess.run([str(out/'check.exe')],env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT);(out/'run.log').write_text(r.stdout);r.check_returncode()
    result=dict(status='passed',checks=int(r.stdout.split()[0]),reference_sha256=sha(ref),extracted_methods_sha256=hashlib.sha256(methods.encode()).hexdigest(),source_sha256=sha(source),
        limitation='Zero-register ADSR compared to pinned software reference; no new PCM engine or original SPU2 hardware waveform.')
    (out/'verification.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
if __name__=='__main__':main()
