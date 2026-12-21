#include "title_animation.hpp"
#include <cassert>
#include <cmath>
#include <cstring>
#include <iostream>
#include <vector>
using namespace eqoa_frontend;
namespace {
std::int32_t reset_random(void*) { return 0x12a; }
void reset_fixture(AnimationState& s) {
    const AnimationCallbacks cb={reset_random,nullptr,nullptr,nullptr,nullptr,nullptr};
    const auto r=animation_reset(s,cb);
    assert(r.valid && r.random_calls==1 && r.shared_bird_delay==192);
}
struct Harness {
    std::vector<std::int32_t> values;
    std::size_t next=0;
    std::vector<float> angles;
    std::vector<AnimationDrawCommand> commands;
    static std::int32_t random(void* p) {
        Harness& h=*static_cast<Harness*>(p);
        assert(h.next<h.values.size());return h.values[h.next++];
    }
    static float sine(float f,void* p) {
        Harness& h=*static_cast<Harness*>(p);h.angles.push_back(f);return 0;
    }
    static void emit(const AnimationDrawCommand& d,void* p) {
        static_cast<Harness*>(p)->commands.push_back(d);
    }
    AnimationCallbacks callbacks() { return {random,sine,emit,this,this,this}; }
    void silent_values() { values.assign(100,17*50);next=0;commands.clear();angles.clear(); }
};
std::vector<AnimationDrawCommand> resource(const Harness& h,std::uint32_t id) {
    std::vector<AnimationDrawCommand> out;
    for (const auto& d:h.commands) if(d.resourceHash==id) out.push_back(d);
    return out;
}
}
int main() {
    unsigned passed=0;
    {
        auto s=animation_cold_start();assert(s.ship_count==0 && s.parity==0 && s.island_phase==0);
        s.sequence_phase=6;s.parity=1;s.island_phase=123;s.crossfade_phase=87;
        s.burst[2]={41,201,283};s.atlas4_count=19;s.atlas4_position=3;
        reset_fixture(s);
        assert(s.ship_count==316 && s.ship_direction==0 && s.atlas4_count==0 && s.atlas4_position==0);
        assert(s.sequence_phase==6 && s.parity==1 && s.island_phase==123 && s.crossfade_phase==87);
        assert(s.burst[2].count==0 && s.burst[2].x==201 && s.burst[2].y==283);++passed;
    }
    {
        auto s=animation_cold_start();reset_fixture(s);auto before=s;
        Harness h;h.silent_values();auto cb=h.callbacks();
        auto r=animation_step(s,true,7,cb);
        assert(r.valid && !r.processed && !r.command_count && h.next==0 && h.angles.empty());
        assert(std::memcmp(&before,&s,sizeof(s))==0);
        cb.random=nullptr;r=animation_step(s,true,15,cb);
        assert(!r.valid && !r.processed && std::memcmp(&before,&s,sizeof(s))==0);++passed;
    }
    {
        auto s=animation_cold_start();reset_fixture(s);Harness h;h.silent_values();
        auto r=animation_step(s,true,15,h.callbacks());
        assert(r.valid && r.processed && r.command_count==6 && r.random_calls==2 && r.sine_calls==2);
        assert(s.ship_count==315 && s.parity==1 && s.sequence_phase==1 && s.island_phase==1 && s.crossfade_phase==1);
        assert(h.commands[0].dstX==73 && h.commands[0].dstY==234 && h.commands[0].flags==0);
        assert(h.commands[1].dstX==293 && h.commands[1].dstY==233);
        assert(h.commands[2].srcX==0 && h.commands[3].srcX==45 && h.commands[4].srcX==90);
        assert(h.commands[5].materialQuad && h.commands[5].dstX==451 && h.commands[5].dstY==110);
        assert(h.angles[0]==0 && h.angles[1]==0);++passed;
    }
    {
        auto a=animation_cold_start();reset_fixture(a);auto b=a;Harness h1,h2;h1.silent_values();h2.silent_values();
        animation_step(a,true,15,h1.callbacks());auto r=animation_step(b,false,15,h2.callbacks());
        assert(std::memcmp(&a,&b,sizeof(a))==0 && h1.next==h2.next && h1.angles==h2.angles);
        assert(r.command_count==2 && h2.commands[0].resourceHash==0x7203c226u && h2.commands[1].resourceHash==0x83917877u);++passed;
    }
    {
        auto s=animation_cold_start();reset_fixture(s);Harness h;
        h.values={0,17*50,17*42,0,17*3};auto r=animation_step(s,true,15,h.callbacks());
        assert(r.random_calls==5 && h.next==5 && s.burst[0].count==60 && s.burst[0].x==234 && s.burst[0].y==307);
        assert(s.atlas4_count==22 && s.atlas4_position==3 && resource(h,0xa6ace519u).empty());
        h.silent_values();animation_step(s,true,15,h.callbacks());
        auto burst=resource(h,0x7203c226u);assert(burst[0].dstX==234 && burst[0].srcY==58);
        const float expected=1.0f-14.0f/15.0f;assert(burst[0].alpha==expected);
        auto atlas=resource(h,0xa6ace519u);assert(atlas.size()==1 && atlas[0].srcX==0 && atlas[0].srcY==0 && atlas[0].dstX==204 && atlas[0].dstY==237);
        assert(s.atlas4_count==22);++passed;
    }
    {
        auto s=animation_cold_start();reset_fixture(s);s.burst[0]={31,200,280};Harness h;h.silent_values();
        animation_step(s,true,15,h.callbacks());auto v=resource(h,0x7203c226u);
        assert(v[0].srcX==88 && v[0].srcY==0 && v[0].alpha==1.0f && v[0].dstX==200);
        s.burst[0]={16,200,280};h.silent_values();animation_step(s,true,15,h.callbacks());v=resource(h,0x7203c226u);
        assert(v[0].srcY==29 && v[0].alpha==1.0f);
        for(int i=0;i<8;++i)s.burst[i]={60,184+i,265};
        h.values={0,17*50};h.next=0;h.commands.clear();
        auto r=animation_step(s,true,15,h.callbacks());assert(r.random_calls==2 && h.next==2);++passed;
    }
    {
        auto s=animation_cold_start();reset_fixture(s);s.ship_count=216;Harness h;h.silent_values();
        animation_step(s,true,15,h.callbacks());auto v=resource(h,0x83917877u);
        assert(s.ship_count==216 && v.size()==3 && v[0].dstX==309 && v[0].dstY==289 && v[0].flags==6 && v[1].flags==4);
        h.silent_values();animation_step(s,true,15,h.callbacks());assert(s.ship_count==215);
        s.ship_count=1;s.parity=1;h.values={17*50,17*599,17*50};h.next=0;h.commands.clear();
        auto r=animation_step(s,true,15,h.callbacks());v=resource(h,0x83917877u);
        assert(r.random_calls==3 && s.ship_count==1115 && s.ship_direction==1 && v[0].dstX==93);
        s.ship_count=215;h.silent_values();animation_step(s,true,15,h.callbacks());v=resource(h,0x83917877u);
        assert(v[0].flags==7 && v[1].flags==5 && v[0].dstX==94);++passed;
    }
    {
        auto s=animation_cold_start();reset_fixture(s);s.crossfade_phase=119;Harness h;h.silent_values();
        animation_step(s,true,15,h.callbacks());auto v=resource(h,0x951f2ec8u);
        assert(v.size()==4 && v[0].srcY==57 && v[1].srcY==0 && v[2].srcX==61 && v[3].srcY==57);
        assert(v[0].alpha==1 && v[1].alpha==1 && v[2].alpha==1 && v[3].alpha==29.0f/30.0f && s.crossfade_phase==30);
        h.silent_values();animation_step(s,true,15,h.callbacks());v=resource(h,0x951f2ec8u);assert(v.size()==1 && v[0].alpha==1);++passed;
    }
    {
        auto s=animation_cold_start();reset_fixture(s);s.atlas4_count=22;s.atlas4_position=0;Harness h;
        unsigned draws=0;bool seen[12]={};
        while(s.atlas4_count!=0) {
            h.silent_values();animation_step(s,true,15,h.callbacks());auto v=resource(h,0xa6ace519u);assert(v.size()==1);
            const int idx=v[0].srcY/19+(v[0].srcX==23?6:0);assert(idx>=0 && idx<=10);seen[idx]=true;++draws;
        }
        assert(draws==43);for(int i=0;i<=10;++i)assert(seen[i]);assert(!seen[11]);++passed;
    }
    {
        auto s=animation_cold_start();reset_fixture(s);s.island_phase=0x7fffffff;Harness h;h.silent_values();
        animation_step(s,false,15,h.callbacks());assert(s.island_phase==(-2147483647-1));
        h.silent_values();animation_step(s,false,15,h.callbacks());assert(h.angles[0]<0 && h.angles[1]<0);++passed;
    }
    std::cout << "{\"authored_test_groups_passed\":" << passed << ",\"status\":\"PASS\"}\n";
}
