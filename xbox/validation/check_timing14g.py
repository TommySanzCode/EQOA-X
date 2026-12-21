"""Exercise frozen 14g frame logic without connecting an Xbox or audio device."""
from check_walking import HERE,TOOLS,ENV
from pathlib import Path
import subprocess,tempfile
src=HERE/'runs/boot-focus/fix14g/records/reviewed'
def between(name,start,end):
    x=(src/name).read_text(encoding='utf-8')
    i=x.index(start)
    return x[i:x.index(end,i)]
checks=r'''
#include <cassert>
#include "walk_bridge.hpp"
#include <cmath>
#include <cstdio>
#include <cstring>
struct {unsigned low,high;} filters;
struct {unsigned tick,target; bool attack;} g;
struct {unsigned swing_at,swing_target;bool swing_recent;} s;
enum class Page {play,menu};
struct {Page page;} l;
struct Pad{bool valid;float orbit;};
void walker_aim_axes(Pad* pad,float *orbit,float *pitch){*orbit=pad->orbit;*pitch=0;}
'''
checks+=between('sound.cpp','struct StreamFade {','} stream_fade;')+'};\n'
checks+=between('reports.inc','void search_levels(','unsigned stamp,')
checks+='bool facing(Pad pad){\n'+between('field.cpp','    if(s.swing_recent&&','    if(face&&other')+'    return face;\n}\n'
checks+=r'''
int main(){
    for(unsigned long long ms=0;ms<=0xffffffffull;ms+=ms<65000?1:8191){
        assert(journal_ticks(ms)==ms*98304/100000);
        assert(walker_ticks(ms)==2*(ms*49152/100000));
    }
    unsigned last=0,full=0,rest=0;
    for(unsigned i=1;i<=30000;++i){
        unsigned current=walker_ticks(i*1001/30);
        if(current-last==32)++full;
        else if(current-last==34)++rest;
        else assert(false);
        last=current;
    }
    printf("PASS 30000 frames at 30000/1001 Hz, %u full steps and %u with two ticks left\n",full,rest);
    StreamFade fade;
    assert(fade.step(false,true,false)==StreamFade::Start);
    assert(fade.volume(16383)==16383);
    for(int i=0;i<40;i++)assert(fade.step(true,false,false)==StreamFade::Keep&&!fade.falling);
    // Switching slots primes a fade. The old track must reach zero even
    // when the requested name changes back during the transition.
    assert(fade.step(true,true,false)==StreamFade::Keep&&fade.falling);
    for(int i=1;i<=20;i++){
        auto result=fade.step(true,i<10,false);
        assert(std::fabs(fade.level-(20-i)*.05f)<.00001f);
        assert(result==(i==20?StreamFade::Silence:StreamFade::Keep));
    }
    assert(fade.step(false,true,false)==StreamFade::Start&&fade.level==1);
    // StopBgm on the active slot starts the first decrement immediately.
    assert(fade.step(true,true,true)==StreamFade::Keep);
    assert(fade.volume(10000)==9500);
    for(int i=2;i<=20;i++)assert(fade.step(true,true,false)==(i==20?StreamFade::Silence:StreamFade::Keep));
    assert(fade.step(false,false,false)==StreamFade::Keep);
    s={0xffffff00u,341,true};g={s.swing_at+1017,341,false};
    assert(facing({true,0})&&!facing({true,.1f}));
    ++g.tick;assert(!facing({true,0})&&!s.swing_recent);
    g.attack=true;assert(facing({true,.7f}));
    g.attack=false;g.target=342;s.swing_recent=true;s.swing_at=g.tick;
    assert(!facing({true,0}));
    for(unsigned i=1;i<=60;i++){
        search_levels(i);
        assert(filters.low>=1&&filters.low<=i&&filters.high>=i&&filters.high<=60);
    }
    search_levels(1);assert(filters.low==1&&filters.high==4);
    search_levels(40);assert(filters.low==30&&filters.high==53);
    search_levels(60);assert(filters.low==45&&filters.high==60);
    puts("PASS 20-step priority fades, swing expiry through wrap, camera override and S2 search bands");
}
'''
with tempfile.TemporaryDirectory(dir=HERE/'runs') as tmp:
    cpp=Path(tmp)/'framer.cpp'
    cpp.write_text(checks,encoding='utf-8')
    exe=cpp.with_suffix('.exe')
    subprocess.run([TOOLS/'g++.exe','-std=gnu++17','-O2','-fno-fast-math','-I',src,cpp,'-o',exe],env=ENV,check=True)
    subprocess.run([exe],env=ENV,check=True,timeout=15)
