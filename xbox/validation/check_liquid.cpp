// Desktop replay of the actual player, terrain selector and camera. Reuse
// the local media adapters without launching a console or joining a host.
#define main unused_walk_test_main
#include "walk_test.cpp"
#undef main
#include "region.cpp"
#include <cassert>
namespace region {
#ifdef BEFORE_WATER
constexpr bool prior=true;
#else
constexpr bool prior=false;
static void boundaries(){
    env::Node plane{{0,1,0},0,0x40000000u,0x40000001u};
    env::Leaf samples[2]={{0,0},{0,1}};
    env::Zone z{&plane,1,samples,2};
    auto test=[&](float h,float dy=0.f){
        return water_surface(z,{0,h,0},{1,h,0},{0,h+dy,1});
    };
    assert(test(0)&&test(-.015625f)&&test(.015625f));
    assert(!test(-.0625f)&&!test(.0625f)&&!test(0,.001f));
    samples[0].flags=1;assert(!test(0));   // entirely submerged
    samples[0].flags=0;
    for(unsigned f:{0u,2u,4u,8u}){samples[1].flags=f;assert(!test(0));}
    samples[1].flags=1;
    z.leaf_count=1;assert(!test(0));       // missing below
    plane.front=0x40000002u;z.leaf_count=2;assert(!test(0)); // missing above
    z={};assert(!test(0));                 // missing zone
}
#endif
static void test_sweep(float x,float z,unsigned kept,unsigned floe,unsigned ground){
    const float at[]={x,50,z};
    assert(media_open_world(0,at));
    static Triangle ref[32767];
    auto cast=[&](Triangle *faces,unsigned cap,bool cam){
        return select(x,50,z,x,32,z,.32f,faces,cap,cam);
    };
    auto n=cast(ref,32767,false);
    assert(n&&n<=32767);
    unsigned shelf=0,ice=0,bed=0;
    for(unsigned k=0;k<n;k++){
        const auto &f=ref[k];
        if(f.a.y==48.6875f&&f.b.y==f.a.y&&f.c.y==f.a.y)++shelf;
        if(f.strip==1536)++ice;
        if(f.a.y<42.f&&f.b.y<42.f&&f.c.y<42.f)++bed;
    }
    for(int i=0;i<4;i++){
        const bool old=sweep.overflow;
        sweep.overflow=(i&2)!=0;
        assert(cast(tris,32767,i&1)==n);
        assert(!memcmp(ref,tris,n*sizeof(Triangle)));
        assert(cast(tris,unsigned(n-1),i&1)==~size_t(0));
        sweep.overflow=old;
    }
    assert(shelf==(prior?4u:0u)&&n==kept+shelf);
    assert(ice==floe&&bed==ground);
    printf("sweep %.1f %.1f count %zu water %u ice %u bed %u\n",x,z,n,shelf,ice,bed);
}
// Start by the docks, move offshore, release both sticks to float, then
// back up to dry ground. Stick axes are raw SDL values with Y positive down.
static void replay(int mode,bool dive){
    const float at[]={13066,52,4354};
    assert(walker_enter(0,at,0.f));
    walker_style(mode,1.68f);
    RwlFrame v{};
    unsigned moving=0,idle=0,wet=0;
    float low=100;
    for(int i=0;i<640;++i){
        RwlPad pad{1};
        if(i>=15&&i<140)pad.ly=-32767;
        if(i>=190&&i<600)pad.ly=32767;
        if(dive&&i>=60&&i<95)pad.ry=27000;
        if(dive&&i>=95&&i<150)pad.ry=-27000;
        assert(!rwl_frame(&pad,33u*(i+1),&v)&&v.supported&&!v.failures);
        if(v.walk_flags&12)wet++;
        if(v.locomotion==12)moving++;
        if(v.locomotion==13)idle++;
        if(i<190)low=fminf(low,v.walker[1]);
        if(i==189){
            assert(v.walker[2]>4388&&v.walker[2]<4391);
            if(prior){
                assert(!wet&&!moving&&!idle&&fabsf(v.walker[1]-48.6875f)<.01f);
            }else{
                assert(moving>50&&idle&&v.locomotion==13&&(v.walk_flags&8));
                assert(fabsf(v.walker[1]-47.5f)<.04f);
                if(dive)assert(low<45);
            }
        }
    }
    if(!prior)assert((v.walk_flags&1)&&!(v.walk_flags&12)&&v.walker[1]>50&&v.walker[2]<4357);
    printf("mode %d dive %d wet %u swim %u float %u low %.2f end %.2f %.2f %.2f flags %x\n",
           mode,int(dive),wet,moving,idle,low,v.walker[0],v.walker[1],v.walker[2],v.walk_flags);
}
}
int main(){
    assert(reserve_media()&&media_init());
#ifndef BEFORE_WATER
    region::boundaries();
#endif
    region::test_sweep(13066.f,4365.f,2,0,0);
    region::test_sweep(13066.f,4392.f,2,0,2);
    region::test_sweep(13015.8f,4386.1f,10,6,4);
    for(int mode:{0,2,3})region::replay(mode,false);
    if(!region::prior)region::replay(3,true);
    return 0;
}
