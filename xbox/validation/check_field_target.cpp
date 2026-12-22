// The normal walk and camera implementation with synthetic scene geometry.
// No network, credentials, game launch or writes to game data.
#include <cassert>
#include <cstdio>
#include <cstring>
#include <initializer_list>
#include "port.h"
#include "session.h"
#include "field_target.hpp"
#include "ui_data.hpp"
#include "walk_bridge.cpp"

static bool near_value(float a,float b){return std::fabs(a-b)<.0001f;}
extern "C" int media_open_world(unsigned,const float*){return 1;}
extern "C" int media_around(const float*){return 1;}
extern "C" float sky_distance(unsigned,const float*){return 640;}

namespace region {
eqoa_environment::World world{};
int blocked=0;
unsigned rays=0;
std::size_t select(float sx,float sy,float sz,float ex,float,float ez,float,
                   eqoa_sphere::Triangle *out,std::size_t,bool camera){
    assert(camera);
    ++rays;
    if(blocked<0)return ~std::size_t(0);
    if(!blocked||(blocked==1&&rays>1))return 0;
    // Front-facing wall per selected bearing. Use the production sphere
    // sweep to find the actual contact, including its radius.
    const float h=std::atan2(ex-sx,ez-sz);
    const float x=std::sin(h),z=std::cos(h),distance=blocked==3?.7f:2.f;
    auto at=[&](float side,float height){
        return eqoa_sphere::Vec3{sx+x*distance+z*side,sy+height,sz+z*distance-x*side};
    };
    out[0]={at(-9,-9),at(0,10),at(9,-9),0,0,0};
    out[1]={out[0].a,out[0].c,out[0].b,0,1,0};
    return 2;
}
}

unsigned sends=0,sent=0,animated=0;
extern "C" int command(unsigned kind,unsigned id,unsigned b){
    assert(kind==TARGET&&b&&b<0x80000000u);++sends;sent=id;return 1;
}
extern "C" int actor_slot(unsigned id,int slot,float *m){
    assert(slot==4);
    if(!animated||animated!=id)return 0;
    m[12]=0;m[13]=0;m[14]=5;return 2;
}
extern "C" int request(unsigned k,const void *p,unsigned bytes){
    assert(k==MEMBER_QUERY&&bytes==48);
    const unsigned *v=static_cast<const unsigned*>(p);sent=v[0];++sends;
    assert(v[1]&&v[1]<0x80000000u&&!strcmp(reinterpret_cast<const char*>(v+2),"Cleric"));
    return 1;
}
namespace character_options {constexpr unsigned same_floor=1;unsigned char local;}
namespace target_test {
constexpr unsigned none=~0u;
Link s{};
RwlFrame view{};
struct {unsigned target=none,attack=0,attack_seen=0,inspect_id=none;bool group_target=false;field_target::Aim aim;} g;
#include "field_target_flow.inc"

Entity &add(unsigned id,float x,float y,float z){
    auto &e=s.entities[s.entity_count++];
    e={};
    e.id=id;e.flags=1u<<16;e.model=1;e.pos[0]=x;e.pos[1]=y;e.pos[2]=z;return e;
}
void run(){
    const float pos[3]={},forward[]={0,0,1};
    camera_look(&view,pos,forward,0);
    s.player.who.id=1;s.pet=2;s.members=2;
    s.group[0].id=1;s.group[1].id=3;
    add(1,0,0,3);add(2,0,0,3);add(3,.2f,0,4);
    add(4,0,0,200); // Exact distance boundary, valid only in centre mode.
    add(5,.1f,0,5);add(6,.1f,0,5);
    add(7,0,0,1).role=3;add(8,0,0,1).flags=0;
    add(9,0,0,1).model=0;add(10,0,0,-2);
    add(11,.1f,0,4).gait=14;
    g.attack=1;s.target_info=true;
    for(unsigned expected: {5u,6u,11u,5u}){
        next_target(false);assert(sent==expected&&g.target==sent&&!g.attack&&!s.target_info);
    }
    for(unsigned expected: {1u,3u,2u,1u}){next_target(true);assert(sent==expected);}
    target(5);next_target(false);assert(sent==5); // list change resets
    target_centre();assert(sent==4&&g.aim.alpha==1);
    const auto before=sends;
    for(int i=0;i<20;i++)target_centre();
    assert(before==sends&&g.aim.alpha==.5f);
    animated=3;target_centre();assert(sent==3&&g.aim.alpha==1);
    s.entity_count=0;target_centre();assert(sent==none);
    const auto once=sends;target_centre();assert(sends==once);
    s.live_flags=1u<<29;strcpy(s.group[1].name,"Cleric");target(3);
    assert(sent==3&&s.selected==3&&s.select_nonce);s.live_flags=0;
    assert(field_target::floor_penalty(-6)==1.5f&&field_target::floor_penalty(3)==0);
    assert(field_target::floor_penalty(4.5f)==.75f);
    add(50,0,6,17);add(51,0,0,21);
    g.target=none;next_target(false);assert(sent==50);
    character_options::local=1;g.target=none;next_target(false);assert(sent==51);
    next_target(false);assert(sent==50);
    character_options::local=0;s.entity_count=0;
    // The port's roster can exceed the PS2's 24 active entities. Fill it
    // in strictly decreasing score order to exercise every insertion.
    for(unsigned i=0;i<MAX_ENTITIES;++i)add(400+i,0,0,100.f-i);
    for(unsigned i=0;i<MAX_ENTITIES;++i){
        next_target(false);assert(sent==400+MAX_ENTITIES-1-i);
    }
    next_target(false);assert(sent==400+MAX_ENTITIES-1);
}
}

void gestures(){
    field_target::Aim a;
    const float dir[]={0,0,1},from[]={0,2,-4},feet[]={0,0,0};
    unsigned start=~0u-150;
    a.arm(PAD_RT,start);
    assert(!a.tick(start+300,PAD_RT,3,dir,1,0)&&!a.manual);
    assert(!a.tick(start+301,0,3,dir,1,0)&&!a.manual);
    a.arm(PAD_LT,start);
    assert(!a.tick(start+301,PAD_LT,3,dir,1,0)&&a.manual&&!a.active());
    float eye[3],forward[3];
    for(unsigned i=1;i<=200;i++){
        assert(!a.tick(start+301+i,PAD_LT,3,dir,1,0));
        a.camera(from,dir,feet,1.6f,eye,forward);
        assert(near_value(eye[2],-4*std::cos(.5f*field_target::pi*i/200)));
    }
    assert(a.active()&&near_value(eye[1],1.6f)&&near_value(a.heading,0));
    RwlPad pad{1,0,0,32767,-32768,0};
    float turn=0,pitch=0;walker_aim_axes(&pad,&turn,&pitch);
    assert(near_value(turn,-1)&&near_value(pitch,-1));
    for(int i=0;i<100;i++)a.steer(turn,pitch);
    assert(a.heading>=0&&a.heading<2*field_target::pi&&a.pitch==-field_target::limit);
    assert(a.tick(start+502,0,3,dir,1,0)&&!a.active());
    for(unsigned i=1;i<=201;i++){
        assert(!a.tick(start+502+i,0,3,dir,1,0));
        a.camera(from,dir,feet,1.6f,eye,forward);
        assert(near_value(1,forward[0]*forward[0]+forward[1]*forward[1]+forward[2]*forward[2]));
    }
    assert(a.amount==0);
    a.arm(PAD_RT,500);
    assert(!a.tick(801,PAD_RT,0,dir,.7f,.5f)&&a.active()&&a.heading==.7f&&a.pitch==.5f);
    assert(a.tick(802,0,0,dir,.7f,.5f)&&!a.active()&&!a.amount);
    // Fixed view uses body heading. A cancelled incomplete zoom must
    // reverse smoothly and stay inactive while the old trigger is held.
    a.arm(PAD_LT,1000);
    a.tick(1301,PAD_LT,2,dir,2,.2f);
    a.tick(1351,PAD_LT,2,dir,2,.2f);
    assert(a.amount==.25f&&a.heading==2&&!a.active());
    assert(a.tick(1352,0,2,dir,2,.2f));
    a.tick(1402,PAD_LT,2,dir,2,.2f);
    assert(!a.manual&&!a.amount);
}

void menu(){
    const float feet[]={0,0,0};
    assert(walker_enter(0,feet,0));walker_style(3,1.6f);
    const auto before=*storage;
    RwlFrame base{};base.supported=1;base.frame=123;
    for(const auto &race:disc_ui::cameras){
        auto out=base;region::rays=0;
        const auto *v=race.play;
        assert(walker_menu_camera(&out,v)&&region::rays==1);
        assert(near_value(out.camera_origin[1],v[0]+sinf(v[2])*v[3]));
        assert(near_value(out.camera_origin[2],cosf(v[2])*v[3]));
        assert(near_value(out.camera_direction[2],-cosf(v[2])));
        assert(out.frame==123&&out.far_value==640);
    }
    const auto *v=disc_ui::cameras[0].play;
    region::rays=0;region::blocked=1;auto side=base;
    assert(walker_menu_camera(&side,v)&&region::rays==2);
    assert(side.camera_origin[0]>0&&near_value(side.camera_origin[0],side.camera_origin[2]));
    region::rays=0;region::blocked=2;auto clipped=base;
    assert(walker_menu_camera(&clipped,v)&&region::rays==9);
    assert(near_value(clipped.camera_origin[2],1.5f));
    for(int blocked: {3,-1}){
        auto out=base;region::blocked=blocked;
        assert(!walker_menu_camera(&out,v)&&!std::memcmp(&out,&base,sizeof out));
    }
    assert(!std::memcmp(storage,&before,sizeof before));
    region::rays=0;region::blocked=1;
    walker_end_aim(0);
    assert(region::rays==2&&storage->walk.f(0xbc)==0);
    const auto saved=storage->camera.current.position;
    assert(saved.x<0&&near_value(saved.x,saved.z));
    region::rays=0;region::blocked=2;
    walker_end_aim(2.f);
    assert(region::rays==8&&storage->camera.current.position.x==saved.x);
    region::blocked=0;
    for(int mode: {3,2,0}){
        walker_style(mode,1.6f);
        walker_end_aim(1.5f);
        float expected=mode==3?0.f:1.5f;
        assert(storage->walk.f(0xbc)==expected&&storage->walk.f(0x144)==expected);
        assert(near_value(atan2f(session->view.x,session->view.z),1.5f));
        if(mode==3)assert(storage->camera.current.position.x<-.1f);
    }
    // Real-scale coordinates, a non-cardinal heading and a moving seat.
    // The second sweep must check the final eye against the current anchor.
    const float large[]={13082.4f,54.126f,4312.3f};
    assert(walker_enter(0,large,.73f));walker_style(0,1.6f);
    storage->walk.setv(0xb0,{large[0]+.25f,large[1],large[2]});
    const auto moved=*storage;
    for(const auto &race:disc_ui::cameras){
        auto out=base;region::rays=0;
        const auto *preset=race.play;
        assert(walker_menu_camera(&out,preset)&&region::rays==2);
        const auto radius=std::cos(preset[2])*preset[3];
        assert(std::fabs(out.camera_origin[0]-large[0]-.25f-radius*sinf(.73f))<.001f);
        assert(std::fabs(out.camera_origin[2]-large[2]-radius*cosf(.73f))<.001f);
    }
    assert(!std::memcmp(storage,&moved,sizeof moved));
}

int main(){
    target_test::run();
    gestures();
    menu();
    std::puts("Passed target lists and reticle updates, hold and release, 10 race cameras, collision and fallback.");
}
