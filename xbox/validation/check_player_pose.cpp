// Replay the real movement, slot dispatch, playback and bone transform code.
// Audio and draw submission use desktop stubs. No host or console is required.
#define main unused_walk_test_main
#include "walk_test.cpp"
#undef main
#include "player_pose.hpp"
#include "shared_pose.hpp"
#include <cassert>

extern "C" void sound_actor(EqoaPlayer*,const float*,unsigned,unsigned,float){}
namespace {
constexpr unsigned N=48;
float camera[3];
unsigned clock_ms,frame;
namespace sweep {unsigned strips[1];}
#include "actor_reader.inc"

bool near_value(float a,float b){return fabsf(a-b)<.0001f;}

void center(){
    for(float scale:{.77f,1.f,1.22f}){
        PlayerPose pose{};
        auto sample=[&](unsigned now,unsigned flags,float pitch){
            Creature a{};a.model=1;a.heading=.72f;
            pose.apply(a,now,flags,pitch,1.2f,scale);
            return a;
        };
        const float sink=1.2f*(1.f-scale);
        sample(0,0,0);
        assert(!sample(400,8,0).pos[1]);
        assert(!sample(401,8,0).pos[1]);
        assert(near_value(sample(601,8,0).pos[1],sink*.5f));
        assert(near_value(sample(801,8,0).pos[1],sink));
        sample(802,4,.8f);
        auto a=sample(1002,4,-.4f);
        assert(near_value(a.pitch,.4f));
        // Local point at height 1.2 stays on the same vertical axis.
        float y=1.2f*scale;
        assert(near_value(a.pos[0]+y*sinf(a.pitch)*sinf(a.heading),0));
        assert(near_value(a.pos[1]+y*cosf(a.pitch),y+sink*.5f));
        assert(near_value(a.pos[2]+y*sinf(a.pitch)*cosf(a.heading),0));
        assert(near_value(sample(1202,0,0).pitch,.8f));
        sample(1203,0,0);
        a=sample(1603,0,0);
        assert(!a.pitch&&!a.pos[0]&&!a.pos[1]&&!a.pos[2]);
    }
}
void replay(int mode,int lx,int rx,unsigned expected){
    const float at[]={13066,52,4354};
    // Face the opposite way for the left strafe to use the same clear path.
    assert(walker_enter(0,at,lx<0?3.14159265f:0.f));
    walker_style(mode,1.68f);
    actors_clear();
    const ActorInfo *model=media_actor(1640644319);
    assert(model);
    float max_gap=0;
    unsigned land=0,blends=0;
    for(int i=0;i<95;++i){
        RwlFrame v{};
        RwlPad pad{1};
        if(i>=35){pad.rx=rx;pad.lx=lx;}
        frame++;clock_ms=33u*frame;shared_poses.reset();
        assert(!rwl_frame(&pad,clock_ms,&v)&&v.supported&&!v.failures);
        auto sprite=walker_sprite();
        assert(near_value(sprite.height,1.2f));
        if(sprite.gait==7){land++;assert(v.locomotion==0);}
        else assert(sprite.gait==v.locomotion);
        if(i>=45)assert(sprite.gait==expected);
        Creature c{};c.model=model->id;c.instance=7;c.local=1;c.gait=sprite.gait;
        c.heading=v.walker_heading;memcpy(c.pos,v.walker,sizeof c.pos);
        memcpy(camera,v.camera_origin,sizeof camera);
        Player *p=actor(c,model);
        assert(p&&p->animated&&p->update(c,clock_ms));
        const auto &slot=p->player.state.current[1];
        if(expected&&slot.slot==int(expected)){
            const auto &t=p->player.plays[slot.playback].time;
            if(t.blend){
                assert(t.duration==250&&near_value(t.weight,(clock_ms-t.started)/250.f));
                blends++;
            }
        }
        if(i<50)continue;
        assert(slot.slot==int(expected));
        const auto &time=p->player.plays[slot.playback].time;
        if(expected){
            const bool side=expected>=10;
            assert(time.clip==(side?149:143));
            assert(near_value(time.rate,10));
            assert(near_value(time.speed,(expected%2?-1.f:1.f)*(side?.82f:.65f)));
        }
        auto foot=[&](int k){return p->skeleton[p->head->fx_nodes[k]].model.m[3];};
        float d=0;
        for(int k=0;k<3;k++){float diff=foot(5)[k]-foot(6)[k];d+=diff*diff;}
        max_gap=fmaxf(max_gap,sqrtf(d));
    }
    printf("mode %d slot %u landing requests %u peak foot gap %.3f model units\n",mode,expected,land,max_gap);
    assert(land==1);
    if(expected)assert(blends==8); // ages 0, 33 ... 231, over by 264 ms
    if(expected>=10)assert(max_gap>1.3f&&max_gap<1.41f);
    else assert(max_gap>.3f&&max_gap<.40f);
}
}
int main(){
    assert(reserve_media()&&media_init());
    center();
    replay(2,0,32767,5);replay(2,0,-32768,4);
    replay(2,32767,0,11);replay(2,-32768,0,10);
    replay(3,0,32767,0);replay(2,9000,32767,5);
}
