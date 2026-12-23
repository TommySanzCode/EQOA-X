// Standalone feedback, authored-profile and camera-plane contracts.
#include "view_budget.hpp"
#include "frustum.hpp"
#include "sky.h"
SceneWeather lighting{};
#include <cassert>
#include <cstdio>
#include <cmath>
#include <algorithm>
#include <random>
using view_budget::Range;
static float step(Range &r,unsigned dt,float near_z=250,float end=800,bool liquid=false,
                  unsigned render=35,unsigned geometry=45000){
    const float a=near_z,b=end;
    float cut=r.apply(900,near_z,end,liquid);
    assert(r.native==b&&r.shown==end&&end<=b&&near_z<=a&&near_z<end);
    if(!cut)assert(near_z==a&&end==b);
    else assert(!liquid&&cut==end&&end>=Range::floor_z&&end<b);
    r.present(dt,render,geometry);
    return end;
}
static void feedback(){
    Range r{};
    assert(!r.fixed);
    for(int j=0;j<500;j++)assert(step(r,j%3==0?34:33)==800);
    for(int j=0;j<300;j++)assert(step(r,j%45==20?340:17)==800);
    for(int j=0;j<50;j++)assert(step(r,100,250,800,false,6,6000)==800);
    assert(!r.steps);
    r.reset();
    assert(step(r,143)==800&&step(r,143)==800&&step(r,143)<800);
    float last=r.shown;
    for(int n=0;n<30;n++){
        float f=step(r,143);
        assert(f<=last&&f>=last*.8199f);
        if(n%4==0)printf(" %u",unsigned(f));
        last=f;
    }
    assert(last==Range::floor_z&&r.lowest==Range::floor_z&&r.limited_ms);
    puts(" sustained load");
    // Pauses and sporadic stalls do not inflate the cost of the next frame.
    r.pause();
    assert(!r.samples&&!r.steady);
    assert(step(r,6000)==last);
    assert(step(r,100,0,20,true)==20);
    assert(step(r,100,12,60)==60);
    assert(step(r,100,132,150)==150);
    for(unsigned i=0;i<200;i++)assert(step(r,i%3==0?34:33)==last);
    for(unsigned i=0;i<20;i++)assert(step(r,16)==last);
    // Allow up to 1.36 extra seconds to recover from 72 to 96.
    for(unsigned i=0;i<880;i++){
        if(i==80+65)assert(r.shown>=96);
        float f=step(r,17);
        assert(f>=last&&f<=last*1.006f);
        if(i%100==0)printf(" %u",unsigned(f));
        last=f;
    }
    puts(" recovery");
    assert(last==800&&!r.cap);
    r.reset();r.cap=r.goal=Range::busy_z;
    for(unsigned i=0;i<800;i++)last=step(r,17);
    assert(last==800&&!r.cap);
    for(unsigned i=0;i<75;i++)step(r,50);
    assert(r.cap<800);
    r.toggle();
    for(unsigned i=0;i<80;i++)assert(step(r,120)==800);
    r.reset();
    assert(r.fixed&&!r.steps&&!r.lowest&&!r.limited_ms);
    r.toggle();
    for(unsigned i=0;i<76;i++)step(r,37);
    assert(r.shown<800);
    r.reset();
    assert(step(r,16)==800&&!r.fixed);
    // One expensive frame cannot trigger a shorter view on its own,
    // even at a boundary between the regular trimmed windows.
    for(unsigned n=0;n<20;n++){
        r.reset();
        for(unsigned j=0;j<64;j++)assert(step(r,j==n?110:18)==800);
        assert(!r.steps);
    }
    for(unsigned n : {0u,800u,1024u,1536u,2304u,3072u}){
        r.reset();r.prime(n*1024,800);
        float expected=n>=2304?160:n>=1536?224:n>=1024?320:800;
        assert(step(r,18)==expected);
        r.prime(4*1024*1024,800);
        assert(step(r,17)==expected);
        assert(step(r,50,12,130)==130&&step(r,48,0,180,true)==180);
    }
    r.reset();r.toggle();r.prime(3*1024*1024,800);
    assert(step(r,70)==800&&step(r,70)==800&&step(r,70)==800);
    r.toggle();r.reset();
    // At the ordinary 96-unit limit, a short turn or time spent
    // elsewhere must leave the emergency band locked.
    r.cap=r.goal=Range::busy_z;
    for(int i=0;i<8;i++)assert(step(r,50)==Range::busy_z);
    r.pause();
    assert(!r.rendered&&!r.pressure);
    for(int i=0;i<120;i++)assert(step(r,50,250,800,false,12,31000)==Range::busy_z);
    for(int i=0;i<120;i++)assert(step(r,50,250,800,false,28,2000)==Range::busy_z);
    for(int i=0;i<120;i++)assert(step(r,35)==Range::busy_z);
    for(int i=0;i<100;i++)step(r,45);
    assert(r.shown==Range::floor_z);
    r.pause();
    assert(step(r,50,12,130)==130&&step(r,50,0,180,true)==180);
    for(unsigned ms : {36u,40u,45u,50u,75u,143u}){
        r.reset();
        unsigned slow=0;
        while(slow<10000&&r.shown!=Range::floor_z){
            step(r,ms);
            slow+=ms;
        }
        printf("Frame %u ms, full to minimum in %u ms\n",ms,slow);
        assert(r.shown==Range::floor_z&&slow<8000);
        for(int j=0;j<60;j++)assert(step(r,33)==Range::floor_z);
    }
    for(int k=0;k<100000;k++){
        r.cap=Range::floor_z+float(k%750);
        float end=1.f+float((k*337)%899);
        const float a=(end-.5f)*(k%63)/63;
        step(r,16,a,end,k%47==0);
    }
}
static void horizon(){
    Range r{};
    for(unsigned cap : {0u,72u,84u,96u,120u,160u,224u,320u,500u,780u,799u,800u}){
        r.cap=float(cap);
        float start=250,end=800;
        lighting.clip_z=r.apply(900,start,end,false);
        lighting.haze=r.haze();
        assert(lighting.haze>=0&&lighting.haze<=1);
        assert((cap==0||cap>=800)==(lighting.haze==0));
        if(cap&&cap<=640)assert(lighting.haze==1);
        if(cap==96)assert(start==56&&end==96);
        if(cap==72)assert(start==47&&end==72);
        float previous=0;
        for(int i=-200;i<=200;i++){
            const float y=i*.005f;
            const float q[]={0.f,y,sqrtf(std::max(0.f,1-y*y))};
            const float u=sky_visibility(q);
            assert(u>=0&&u<=1&&u>=previous);
            if(i<=0)assert(u==1-lighting.haze);
            if(i>=140||!lighting.clip_z)assert(u==1);
            const float other[]={q[2]*83,q[1]*83,0};
            assert(fabsf(u-sky_visibility(other))<.00001f);
            previous=u;
        }
    }
    lighting.clip_z=96;lighting.haze=1;
    lighting.horizon[0]=.62f;lighting.horizon[1]=.55f;
    const float east[]={1,.6f,0},west[]={-1,.6f,0};
    assert(sky_visibility(east)==0&&sky_visibility(west)>.6f);
    assert(fabsf(sky_horizon(1,-.0001f,.26f)-sky_horizon(1,.0001f,.26f))<.001f);
    for(int i=0;i<16;i++){
        float a=i*.39269908f;
        float p[]={cosf(a),2.f,sinf(a)};
        assert(sky_visibility(p)==1);
    }
    lighting.clip_z=0;
    assert(sky_visibility(east)==1);
    r.cap=96;
    float a=10,b=150;
    assert(!r.apply(900,a,b,false)&&!r.haze());
    b=900;assert(!r.apply(900,a,b,true)&&!r.haze());
    r.fixed=true;assert(!r.apply(900,a,b,false)&&!r.haze());
    puts("PASS horizon follows elevation and fades out for native, fixed and submerged views.");
}
static void bounds(){
    std::mt19937 random(444);
    std::uniform_real_distribution<float> pos(0,32000),delta(-600,600),len(1,125);
    for(unsigned i=0;i<30000;i++){
        float a=delta(random),b=delta(random)*.002f;
        float m[16]={};
        m[3]=cosf(a)*cosf(b);m[7]=sinf(b);m[11]=sinf(a)*cosf(b);
        float at[]={pos(random),110.f,pos(random)},low[3],high[3];
        for(unsigned k=0;k<3;k++){
            m[15]-=m[k*4+3]*at[k];
            low[k]=at[k]+delta(random);high[k]=low[k]+len(random);
        }
        frustum::View v{};
        v.set(m,frustum::field_y);
        float end=len(random)+160;
        bool hidden=v.beyond(low,high,end);
        for(unsigned mask=0;mask<8;mask++){
            double depth=m[15];
            for(unsigned k=0;k<3;k++)depth+=double(m[k*4+3])*(mask&(1<<k)?high[k]:low[k]);
            if(hidden)assert(depth>end);
        }
        float p[3]={at[0]+m[3]*(end-1)+m[11]*end*.5f,
                    at[1]+m[7]*(end-1),at[2]+m[11]*(end-1)-m[3]*end*.5f};
        // The point is beyond a spherical cutoff but before the fog plane.
        assert(!v.beyond(p,p,end)&&!v.beyond(p,1.f,end));
        for(unsigned k=0;k<3;k++)p[k]=at[k]+m[k*4+3]*(end+10);
        assert(v.beyond(p,p,end)&&v.beyond(p,2.f,end)&&!v.beyond(p,10.f,end));
    }
}
int main(){
    feedback();horizon();
    bounds();
    puts("PASS gameplay timing, pauses, recovery, manual override, profiles and depth guards.");
}
