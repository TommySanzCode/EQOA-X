// Native Xbox movement. Reuse the recovered original integrator and bind
// its environment and sphere queries to streamed world/room data.
#include "walk_bridge.hpp"
#include "camera_visibility.hpp"
#include "region.hpp"
#include "sky.h"
#include "eqoa_pad.h"
#include "projection.hpp"
#include "display_format.h"
#include "../room_input_mode3/update.hpp"
#include "../environment_scene/environment.hpp"
#include "../movement_commit/static_scene.hpp"
#include "../camera_transform/transform.hpp"
#include <cstring>
#include <new>
namespace {
namespace env=eqoa_environment;namespace p=eqoa_player_input;namespace r=eqoa_room_update;namespace ri=eqoa_room_input_mode3;
namespace h=eqoa_heading_math;namespace ct=eqoa_camera_transform;namespace pj=eqoa_room_walk_projection;
// The early camera harness applied its movement command limit (10,000)
// to absolute world coordinates too. Build the same frame at a local origin
// and translate it in world space. Keep the original direction checks.
bool make_view(ct::CameraPrefix &prefix,const ct::Vec3 &eye,const ct::Vec3 &dir,ct::Axes &axes){
    if(!std::isfinite(eye.x)||!std::isfinite(eye.y)||!std::isfinite(eye.z)||
       !ct::calc_axes(prefix,dir,axes)||!ct::write_transform_prefix(prefix,{0,0,0},axes))return false;
    auto translation=[&](ct::Vec3 v){return ((-eye.x)*v.x+(-eye.y)*v.y)+(-eye.z)*v.z;};
    prefix.setv(0x1c,eye);prefix.setv(0xe0,eye);
    prefix.setf(0x60,translation(axes.right));
    prefix.setf(0x64,translation(axes.up));
    prefix.setf(0x68,translation(axes.direction));
    return true;
}
struct Effects {
    unsigned world_id=0;
    r::Call update(float){return {true,0};}
    r::EffectResult apply(r::camera::Vec3 origin,r::camera::Vec3 direction){return {true,origin,direction};}
    r::FarResult far(r::camera::Vec3 v){
        const float eye[]={v.x,v.y,v.z};
        return {true,sky_distance(world_id,eye)};
    }
};
struct Blocking {p::Call blocked(p::Walk&,p::CameraInput&,p::Controls&){return {true,0};}};
struct InputObserver {unsigned count=0;void operator()(std::uint32_t,float,float){++count;}};
struct Before {unsigned count=0;void operator()(const p::Walk&,const p::CameraInput&,const p::Controls&,int){++count;}};
constexpr unsigned capacity=32767;
constexpr std::size_t kOverflow=~std::size_t(0);
inline unsigned long long ticks(){return __builtin_ia32_rdtsc();}
struct Profile {unsigned long long select_cycles=0,query_cycles=0,init_cycles=0;unsigned select_calls=0,query_calls=0,init_calls=0;};
// The sweep returns its last triangle before the HUD starts drawing.
// Both are CPU scratch, owned by the main thread. Begin each object's
// lifetime explicitly. Only the copied HUD texture is visible to the GPU.
struct Sweeps {eqoa_sphere::Triangle triangles[capacity];};
struct CanvasPixels {unsigned pixels[640*480];};
static_assert(sizeof(Sweeps)>=sizeof(CanvasPixels));
static_assert(__is_trivial(Sweeps)&&__is_trivial(CanvasPixels));
alignas(64) unsigned char temporary[sizeof(Sweeps)];
struct Culled {
    Profile profile{};
    std::size_t select(float sx,float sy,float sz,float ex,float ey,float ez,float radius,
                      const eqoa_sphere::Triangle*& out,bool camera=false){
        const auto start=ticks();++profile.select_calls;
        auto *scratch=(new(temporary) Sweeps)->triangles;
        const auto n=region::select(sx,sy,sz,ex,ey,ez,radius,scratch,capacity,camera);
        profile.select_cycles+=ticks()-start;out=scratch;return n;
    }
};
struct CulledTerrain {
    Culled& culled;
    eqoa_movement_fit::Call init(eqoa_movement_fit::Sphere& q,eqoa_movement_fit::Vec3 start,eqoa_movement_fit::Vec3 end,float radius){
        const auto checked=eqoa_sphere::initialize(eqoa_terrain_retry::sphere(start),eqoa_terrain_retry::sphere(end),radius);
        const unsigned long long t0=ticks();++culled.profile.init_calls;
        if(!checked.valid_input){culled.profile.init_cycles+=ticks()-t0;return {false,0};}
        const auto call=eqoa_movement_fit::initialize(q,start,end,radius);culled.profile.init_cycles+=ticks()-t0;return call;
    }
    eqoa_movement_fit::Call query(eqoa_movement_fit::Sphere& q,eqoa_movement_fit::Filter&){
        const eqoa_sphere::Triangle* set;const std::size_t n=culled.select(q.ray.start.x,q.ray.start.y,q.ray.start.z,q.ray.end.x,q.ray.end.y,q.ray.end.z,q.radius,set);
        if(n==kOverflow)return {false,0};
        const unsigned long long t0=ticks();++culled.profile.query_calls;
        const auto event=eqoa_terrain_retry::query_ray(q.ray,q.radius,q.inverse_radius,set,n);culled.profile.query_cycles+=ticks()-t0;
        if(!event.query.valid_input)return {false,0};
        q.ray=event.after;
        return {true,event.query.accepted_this_call?1:0};
    }
};
struct CulledScene {
    using Call=eqoa_movement_commit::Call;using Vec3=eqoa_movement_commit::Vec3;using Sphere=eqoa_movement_commit::Sphere;using Filter=eqoa_movement_commit::Filter;
    using Stage=eqoa_movement_commit::Stage;using EnvRay=eqoa_movement_commit::EnvRay;using EnvFlags=eqoa_movement_commit::EnvFlags;
    CulledTerrain terrain;env::Provider& environment;
    Call init(Sphere& q,Vec3 a,Vec3 b,float radius,Stage){return terrain.init(q,a,b,radius);}
    Call query(Sphere& q,Filter& f,Stage){return terrain.query(q,f);}
    Call redirect(Sphere& q,Vec3 bias){
        const auto result=eqoa_collision_skitter::skitter({q.ray,bias});
        if(!result.valid)return {false,0};
        q.ray=result.state;return {true,result.skittered?1:0};
    }
    Call normalize(Vec3& v){
        if(!eqoa_collision_skitter::bounded(v))return {false,0};
        const auto n=eqoa_collision_skitter::normalize(v);
        if(!eqoa_collision_skitter::finite(v)||!eqoa_collision_skitter::finite(n))return {false,0};
        return {true,n.normalized?1:0};
    }
    Call env_init(EnvRay& q,Vec3 a,Vec3 b,std::uint32_t mask){return environment.init(q,a,b,mask);}
    Call env_query(EnvRay& q){return environment.query(q);}
    EnvFlags env_flags(Vec3 p){return environment.flags(p);}
};
struct CulledCameraQuery {
    Culled& culled;unsigned calls=0,hits=0;
    bool operator()(const r::camera::Query& q,r::camera::Reply& reply){
        const eqoa_sphere::Triangle* set;const std::size_t n=culled.select(q.start.x,q.start.y,q.start.z,q.end.x,q.end.y,q.end.z,q.radius,set,true);
        ++calls;if(n==kOverflow)return false;
        const unsigned long long t0=ticks();++culled.profile.query_calls;
        const auto res=eqoa_sphere::query({q.start.x,q.start.y,q.start.z},{q.end.x,q.end.y,q.end.z},q.radius,set,n);culled.profile.query_cycles+=ticks()-t0;
        if(res.accepted_this_call)++hits;reply={res.accepted_this_call?1:0,res.t};return res.valid_input;
    }
};
struct Storage {p::Walk walk;r::Camera camera;};
using Scene=CulledScene;
struct Session {
    env::Provider environment;Effects effects;Blocking blocking;h::Runtime runtime{1,71,0};ri::Rules<Blocking> rules;
    Culled culled;Scene scene;r::NativeWork<Scene> work;CulledCameraQuery queries;r::IgnoreEvents wi;r::IgnoreCameraEvents ci;ri::Rates rates{1,2};int rate_mode=-1;unsigned rate_percent=100;
    p::Vec3 view{0,0,-1};
    explicit Session(Storage&):environment{region::world},rules{blocking,runtime},culled{},
        scene{{culled},environment},work{scene,{0,-19.6f,0},{0,-1,0}},queries{culled}{}
};
alignas(16) unsigned char state_bytes[sizeof(Session)];
Storage player;
Storage *storage=&player;
Session *session=nullptr;
std::uint32_t frame_index=0,failures=0;
std::uint32_t last_view[16],last_projection[16],last_combined[16];float last_origin[3],last_direction[3];bool have_camera=false;
// Original VIWalkControl::InitParms (CLIENT 0x8a3c10) parameter words, then
// VIWalkControl::Init flag words and the InitIntermediate (0x8a3d88) gain
// arithmetic with the host powf standing in for the PS2 libm routine.
void init_parms(p::Walk& w){
    static const std::uint32_t words[][2]={{0x0,0x20},{0x70,0x3f060a92},{0x4,200},{0x8,0x3f000000},{0x10,0x410d5552},{0x14,0x408d5552},{0x18,0x3fc90fdb},{0x1c,0x3f490fdb},
        {0x20,0x40400000},{0x24,0x3e99999a},{0x2c,0x3f860a92},{0x30,0x3fe66666},{0x38,0x3f99999a},{0x34,0x3f19999a},{0x3c,0x3a83126f},{0x44,0x3f4ccccd},{0x48,0x3ca3d70a},
        {0x54,0x3dcccccd},{0x58,0x3c23d70a},{0x5c,0x3f333333},{0x60,1},{0x64,0xffffffffu},{0x68,0xbfc7c82d},{0x6c,0x3fc7c82d},{0xc,0x40400000},{0x28,0x3f19999a},{0x40,0x3ca3d70a},
        {0x4c,0x3c23d70a},{0x50,0x3c23d70a}};
    for(const auto& e:words)w.set(e[0],e[1]);
}
void init_intermediate(p::Walk& w){
    const float y=float(w.i(0))*0.001f;
    const float f1=std::pow(w.f(0x40),y),f2=std::pow(w.f(0x4c),y),f3=std::pow(w.f(0x48),y),f4=std::pow(w.f(0x50),y);
    w.setf(0x120,(w.f(0x10)-w.f(0x10)*f1)/(f1*y));w.setf(0x124,(w.f(0x18)-w.f(0x18)*f2)/(f2*y));w.setf(0x12c,(w.f(0x20)-w.f(0x20)*f3)/(f3*y));
    w.setf(0x11c,(w.f(0xc)-w.f(0xc)*f1)/(f1*y));w.setf(0x128,(w.f(0x1c)-w.f(0x1c)*f4)/(f4*y));
}
bool initial(p::Walk& w,r::Camera& c,const float *at,float heading){
    w=p::Walk{};c=r::Camera{};
    init_parms(w);w.set(0xf8,1);w.set(0x180,1);
    w.setv(0xb0,{at[0],at[1],at[2]});w.setf(0xbc,heading);w.setf(0xfc,at[1]);
    // SetLocation initializes both the yaw and the idle steering target.
    // A zero target makes a newly arrived character turn north without input.
    w.setf(0x108,heading);w.setv(0x10c,{0.f,1.f,0.f});
    r::commit(w);
    init_intermediate(w);
    const auto d=r::orient::update_directions({heading,0,0});if(!d.valid)return false;
    w.setv(0x74,r::move_vector(d.horizontal));w.setv(0x80,r::move_vector(d.side));w.setv(0x8c,r::move_vector(d.forward));w.setv(0x98,r::move_vector(d.vertical));w.set(0x118,0);
    // Original VIWalkCamera::Init (CLIENT 0x89e390) configuration words, mapped through the recovered camera notes:
    // +0x248 direct enable, +0x24c/+0x278 heights, +0x258/+0x25c damping bases, +0x260/+0x264 distance limits,
    // +0x268/+0x26c pitches, +0x270 radius, +0x274 candidate height, +0x280/+0x284 transition rates, +0x288 contraction
    // threshold, +0x228 initial distance and +0x208 initial pitch (SetLocation). Mode 3 is the authored selection (the
    // initializer default is mode 0). Client camera setup at 0040b960
    // initializes the far plane to 900 before sampling the profiles.
    c.configuration.mode=-1;c.configuration.direct_enabled=true;c.configuration.radius=h::number(0x3f000000);c.configuration.anchor_height=h::number(0x3f8ccccd);
    c.configuration.default_pitch=h::number(0x3f060a92);c.configuration.alternate_pitch=h::number(0x3f860a92);
    c.physics={h::number(0x3c23d70a),h::number(0x3c23d70a),h::number(0x3fc00000),h::number(0x41c80000),h::number(0x40400000),h::number(0x40490fdb),h::number(0x41bc0000),0};
    c.current.angles={heading,h::number(0x3f060a92),0};c.current.radial={h::number(0x3fc00000),0,0};c.current.position={at[0]+1.3f*std::sin(heading),at[1]+1.85f,at[2]+1.3f*std::cos(heading)};c.committed=c.current;
    c.view_height=h::number(0x3fd70a3d);c.look_height=h::number(0x3fd70a3d);c.projection={.1f,900,1.0471976f,4.0f/3};return true;
}
// Original InitCameraIntermediate gain arithmetic (CLIENT 0x89fb14..0x89fb2c): input gains +0x1f0/+0x1f4 from the
// +0x250/+0x254 speed parameters, the +0x258/+0x25c damping bases and the inherited 32 ms step, host powf substituted.
ri::Rates camera_gains(const p::Walk& w,float scale=1.f){
    const float y=float(w.i(0))*0.001f;const float fa=std::pow(h::number(0x3c23d70a),y),fr=std::pow(h::number(0x3c23d70a),y);
    const float angular=h::number(0x3fc90fdb)*scale,radial=h::number(0x413c0000);
    return {(angular-angular*fa)/(fa*y),(radial-radial*fr)/(fr*y)};
}
struct Bytes {std::uint32_t forward,side,orbit,pitch,walk_only;};
void reset_view() {
    const auto& c=storage->camera;
    const auto a=storage->walk.v(0xb0);
    session->view={a.x-c.current.position.x,0,a.z-c.current.position.z};
}
Bytes live_bytes(const RwlPad& pad) {
    const EqoaPadBytes v=eqoa_pad_map_sdl(pad.lx,pad.ly,pad.rx,pad.ry,(pad.buttons&RWL_BUTTON_B)!=0);
    return {v.forward,v.side,v.orbit,v.pitch,v.walk_only};
}
unsigned guide_mode;
float aim[3];
bool riding;
float seat[3];
// Pre-route intent for UpdateControls in view-relative mode. Only the same
// walk/turn commands as the sticks are adjusted. No position is written.
void guide(p::Intent &intent){
    bool orbit_camera=storage->camera.configuration.mode==3;
    if(!orbit_camera)intent.turn=intent.orbit;
    if(guide_mode&WALK_CAST)intent.walk_only=true;
    if(guide_mode&WALK_AUTORUN)intent.forward=1;
    if(guide_mode&(WALK_FACE|WALK_FOLLOW)){
        const auto &w=storage->walk;
        const auto pos=w.v(0xb0);
        float x=aim[0]-pos.x,y=aim[1]-pos.y,z=aim[2]-pos.z;
        float distance=std::sqrt(x*x+z*z);
        if(distance>.0001f){
            intent.has_target=true;
            intent.target_heading=std::atan2(x,z);
        }
        if(!orbit_camera&&intent.has_target){
            float delta=intent.target_heading-w.f(0xbc+0x88);
            if(delta>3.14159265f)delta-=6.28318531f;
            if(delta<-3.14159265f)delta+=6.28318531f;
            if(std::fabs(delta)>.17453292f)intent.turn=delta>0?1:-1;
            else if((guide_mode&WALK_FOLLOW)&&std::fabs(delta)>.08726646f)intent.turn=delta>0?.25f:-.25f;
        }
        if(guide_mode&WALK_FOLLOW){
            // UpdateControls reads m_last.m_orbit.x and the walker's
            // committed angles, before collision alters the visible eye.
            const float yaw=orbit_camera?
                std::fmod(storage->camera.committed.angles.x+3.14159274f,6.2831855f):w.f(0xbc+0x88);
            float diff=intent.target_heading-yaw;
            if(diff>3.14159265f)diff-=6.28318531f;
            if(diff<-3.14159265f)diff+=6.28318531f;
            const float turn=std::fabs(diff);
            if(orbit_camera&&distance>3){
                if(turn>.08726646f)intent.orbit=(diff>0?-1.f:1.f)*(turn>.34906584f?1:.125f);
                if(guide_mode&WALK_INVERTED)intent.orbit=-intent.orbit;
            }
            if(p::under_liquid(w)||p::at_liquid_surface(w)){
                if(!orbit_camera){
                    float dp=-std::atan2(y,distance)-w.f(0xc0+0x88);
                    if(std::fabs(dp)>.08726646f)intent.pitch=(dp>0?1.f:-1.f)*(std::fabs(dp)>.17453292f?1:.25f);
                }else if(y>1)intent.pitch=-1;
                else if(y<-1)intent.pitch=1;
            }
            if(turn>1.0471976f||distance<3)intent.forward=0;
            else{intent.forward=1;if(distance<=6)intent.walk_only=true;}
        }
    }
    if(guide_mode&WALK_LOCKED)intent.forward=intent.side=0;
}
}
extern "C" unsigned *walker_canvas(void){
    return (new(temporary) CanvasPixels)->pixels;
}
extern "C" void walker_ride(const float *point){
    riding=point!=nullptr;
    if(point)std::memcpy(seat,point,sizeof seat);
}
extern "C" void walker_aim_axes(const RwlPad *pad,float *turn,float *pitch){
    const auto b=live_bytes(*pad);
    *turn=p::scale_stick(b.orbit);
    *pitch=p::scale_stick(b.pitch);
}
// ResetView (00419c58). In orbit mode only the camera changes bearing. In fixed and
// first-person modes the body also takes the manual heading. Keep position,
// collision state, pitch and time in both simulation frames.
extern "C" void walker_jump(unsigned race){
    if(!session||riding)return;
    auto &w=storage->walk;
    // Reference Walker::take_off. Change the remembered floor on both
    // physics frames. Let the normal sweep and gravity handle the arc.
    if(!(w.u(0xf8)&1)||(w.u(0xf8)&0x18fc)||w.f(0xcc)>0)return;
    // Community Froglok arc. Disc races keep their original jump.
    const bool frog=race==10;
    float lift=w.f(0xb4)+(frog?1.8f:.9f)+w.f(0x28)+.1f;
    w.setf(0xfc,lift);w.setf(0x184,lift);w.setf(0xcc,frog?10.f:7.1f);
}
extern "C" void walker_end_aim(float heading){
    if(!session||!std::isfinite(heading))return;
    auto &w=storage->walk;
    auto &c=storage->camera;
    if(c.configuration.mode!=3){
        const auto d=r::orient::update_directions({heading,w.f(0xc0),0});
        if(!d.valid)return;
        for(unsigned delta=0;delta<=0x88;delta+=0x88){
            w.setf(0xbc+delta,heading);
            w.setf(0xd4+delta,0);
            w.setf(0xec+delta,0);
            w.setf(0x108+delta,heading);
        }
        w.setv(0x74,r::move_vector(d.horizontal));w.setv(0x80,r::move_vector(d.side));
        w.setv(0x8c,r::move_vector(d.forward));w.setv(0x98,r::move_vector(d.vertical));
    }
    if(c.configuration.mode){
        auto s=r::project(c,w);
        s.heading=std::fmod(heading+3.14159274f,6.2831855f);
        const auto orbit=r::camera::decide_orbit(s,session->queries);
        if(orbit.valid_input&&orbit.callback_ok&&orbit.orbit_found){
            c.current.angles.x=c.committed.angles.x=orbit.orbit_angle;
            if(s.mode==3){
                // SetOrbitAngle (0089f508) writes the same eye in both
                // frames. Without this the prepass restores the old yaw.
                const auto eye=r::camera::current_query(s,orbit.orbit_angle,-s.pitch,
                                                       false,r::camera::Kind::Direct).end;
                c.current.position=c.committed.position=eye;
            }
        }
        // If all bearings are obstructed, let the regular collision
        // handler continue from the previous camera position.
        if(s.mode==3){reset_view();return;}
    }
    session->view={std::sin(heading),0,std::cos(heading)};
}
extern "C" unsigned walker_guide(const RwlPad *pad,unsigned mode,const float *target){
    if(!target)mode&=~(WALK_FOLLOW|WALK_FACE);
    else std::memcpy(aim,target,sizeof aim);
    if(pad&&pad->valid&&!(mode&WALK_LOCKED)){
        auto b=live_bytes(*pad);
        if(std::fabs(p::scale_stick(b.forward))>.7f)mode&=~(WALK_AUTORUN|WALK_FOLLOW);
    }
    if(mode&WALK_FOLLOW)mode&=~WALK_AUTORUN;
    guide_mode=mode;return mode;
}
extern "C" int walker_enter(unsigned id,const float *at,float heading){
    riding=false;guide_mode=0;
    if(!media_open_world(id,at))return 0;
    if(session){session->~Session();session=nullptr;}
    if(!initial(storage->walk,storage->camera,at,heading))return 0;
    session=new(state_bytes)Session{*storage};
    session->effects.world_id=id;
    session->rate_mode=-1;session->rates=camera_gains(storage->walk);reset_view();
    frame_index=failures=0;have_camera=false;
    return 1;
}
extern "C" WalkerSprite walker_sprite(void){
    if(!session)return {};
    // VIWalkControl::UpdateSprite (008a21b0). Landing is a one-update
    // request to the sprite, not a change of the physical locomotion code.
    const auto &w=storage->walk;
    return {(w.u(0x118)&0x10)?7u:w.u(0x188),w.f(0x38)};
}
extern "C" void walker_speed(float speed){
    if(!session||!std::isfinite(speed)||speed<0||speed>200)return;
    auto &w=storage->walk;
    float walking=speed>0?3.f:0.f;
    if(w.f(0x10)==speed&&w.f(0xc)==walking)return;
    w.setf(0x10,speed);w.setf(0xc,walking);init_intermediate(w);
}
// Refresh the two intermediate gains on a change of style or sensitivity.
// Mode 3 keeps the original body turn so automatic facing is unchanged.
extern "C" void walker_turn_rate(int mode,unsigned percent){
    if(!session||(mode!=0&&mode!=2&&mode!=3)||percent<25||percent>300)return;
    if(session->rate_percent==percent&&session->rate_mode==mode)return;
    session->rate_mode=mode;session->rate_percent=percent;
    const float scale=percent==100?1.f:float(percent)/100.f;
    auto &w=storage->walk;
    session->rates=camera_gains(w,scale);
    if(mode!=3){w.setf(0x18,h::number(0x3fc90fdb)*scale);init_intermediate(w);}
}
// Apply SetCameraStyle to both dynamic frames before routing the next
// input. The inherited walk, liquid state and current time are retained.
extern "C" void walker_style(int mode,float height){
    if(!session||(mode!=0&&mode!=2&&mode!=3))return;
    auto &w=storage->walk;auto &c=storage->camera;
    if(c.configuration.mode==mode&&c.view_height==height)return;
    c.configuration.mode=mode;
    constexpr float pi=3.14159274f;
    w.setf(0x68,mode==0?-pi*.5f:-pi*.25f);w.setf(0x6c,pi*.5f);
    w.setf(0x18,mode==3?pi*2:pi*.5f);init_intermediate(w);
    c.view_height=height;c.look_height=mode==3?height:1.68f;
    c.configuration.anchor_height=player_camera::target_height;
    c.configuration.default_pitch=.2617994f;
    c.physics.maximum=mode==3?8.f:25.f;
    c.physics.intermediate=3.5f;
    const float h=w.f(0xbc)+pi;
    const auto at=w.v(0xb0);
    c.current.angles={h,.2617994f,0};
    c.current.radial={3.38f,0,0};c.current.force={0,0,0};
    c.current.position={at.x+3.2648f*std::sin(h),at.y+2.5548f,at.z+3.2648f*std::cos(h)};
    c.committed=c.current;
    // SetOrbitAngleBehind uses the scene before the first visible orbit.
    if(mode==3)walker_end_aim(w.f(0xbc));
    else reset_view();
}
// VIWndFishing::FindWater. Probe only on release. The console uses a
// small positive radius because the shared swept sphere rejects zero.
extern "C" int walker_fish_water(float *point){
    if(!session||!storage)return 0;
    const auto pos=storage->walk.v(0xb0);
    const float h=storage->walk.f(0xbc);
    using V=eqoa_sphere::Vec3;
    const V start{pos.x,pos.y+1,pos.z};
    const V a{pos.x+10*std::sin(h),pos.y+1,pos.z+10*std::cos(h)},b{a.x,pos.y-10,a.z};
    auto clear=[](V from,V to,float t){
        const eqoa_sphere::Triangle *set;
        const auto n=session->culled.select(from.x,from.y,from.z,to.x,to.y,to.z,.01f,set);
        if(n==kOverflow)return false;
        const auto hit=eqoa_sphere::query(from,to,.01f,set,n);
        return hit.valid_input&&(!hit.accepted_this_call||hit.t>=t);
    };
    if(!clear(start,a,1))return 0;
    eqoa_movement_commit::EnvRay water{};
    auto &e=session->environment;
    if(!e.init(water,{a.x,a.y,a.z},{b.x,b.y,b.z},3).supported)return 0;
    auto result=e.query(water);
    if(!result.supported||!result.result||!(water.time>=0&&water.time<=1)||!clear(a,b,water.time))return 0;
    point[0]=a.x;point[1]=a.y+(b.y-a.y)*water.time;point[2]=a.z;return 1;
}
extern "C" void camera_range(RwlFrame *out,unsigned world){
    if(out->portrait)return;
    float z=sky_distance(world,out->camera_origin);
    if(z==out->far_value)return;
    pj::Matrix view,projection,combined;
    if(!pj::init_projection(projection,55.f,EQOAX_FIELD_ASPECT,.1f,z))return;
    std::memcpy(view.words,out->view,64);
    pj::multiply(combined,view,projection);
    std::memcpy(out->projection,projection.words,64);
    std::memcpy(out->combined,combined.words,64);
    out->far_value=z;
}
extern "C" void camera_look(RwlFrame *out,const float *eye,const float *d,int portrait){
    ct::CameraPrefix prefix;ct::Axes axes;pj::Matrix view,projection,combined;
    const ct::Vec3 pos{eye[0],eye[1],eye[2]},dir{d[0],d[1],d[2]};
    if(!make_view(prefix,pos,dir,axes))return;
    out->near_value=0.1f;out->far_value=900;
    if(!pj::init_projection(projection,55.0f,portrait?0.75287354f:EQOAX_FIELD_ASPECT,out->near_value,out->far_value))return;
    for(unsigned i=0;i<16;i++)view.words[i]=prefix.words[12+i];
    pj::multiply(combined,view,projection);
    std::memcpy(out->view,view.words,64);std::memcpy(out->projection,projection.words,64);
    std::memcpy(out->combined,combined.words,64);std::memcpy(out->camera_origin,eye,12);
    std::memcpy(out->camera_direction,&axes.direction,12);out->supported=1;out->portrait=portrait;
}
// ApplyRaceCamera (00413100). Mode 1 frames the player from the front using the
// four race-table floats starting at +0x24. Use a separate projection of
// the walk state so closing the menu needs no restoration or server input.
extern "C" int walker_menu_camera(RwlFrame *out,const float *preset){
    if(!session||!out||!out->supported||out->portrait||!preset)return 0;
    auto s=r::project(storage->camera,storage->walk);
    s.mode=1;
    s.anchor_height=preset[0];
    const float look=preset[1];
    s.pitch=s.committed_pitch=preset[2];
    s.distance=s.committed_distance=preset[3];
    if(!std::isfinite(look)||std::fabs(look)>10||s.distance<.8f||s.distance>25)return 0;
    s.heading=std::fmod(storage->walk.f(0x144),6.2831855f);
    // Query order follows FindOrbitAngle (0x89fc10). Prefer the first
    // clear angle. When all eight are blocked, MoveCamera (0x89edf0)
    // shortens the original ray to its first hit.
    const auto orbit=r::camera::decide_orbit(s,session->queries);
    if(!orbit.valid_input||!orbit.callback_ok)return 0;
    s.heading=orbit.orbit_angle;
    const auto at=s.current_anchor;
    const auto prior=s.committed_anchor;
    const bool same=at.x==prior.x&&at.y==prior.y&&at.z==prior.z&&s.current_vertical==s.committed_vertical;
    r::camera::Vec3 pos;
    if(orbit.orbit_found&&same){
        pos=r::camera::orbit_query(s,s.heading,0).end;
    }else{
        const auto moved=r::camera::decide_move(s,session->queries);
        if(!moved.valid_input||!moved.callback_ok||!moved.has_position)return 0;
        pos=moved.position;
    }
    const float eye[]={pos.x,pos.y,pos.z};
    const float dir[]={at.x-pos.x,((at.y+s.current_vertical)+look)-pos.y,at.z-pos.z};
    // An almost fully obstructed lens would put the eye inside the player.
    if(dir[0]*dir[0]+dir[2]*dir[2]<.8f*.8f)return 0;
    RwlFrame framed=*out;
    framed.supported=0;
    camera_look(&framed,eye,dir,0);
    if(!framed.supported)return 0;
    camera_range(&framed,session->effects.world_id);
    *out=framed;
    return 1;
}
extern "C" uint32_t rwl_frame(const RwlPad* pad,uint32_t now_ms,RwlFrame* out){
    if(!session||!out)return 1;
    // Quantize the session timeline once, never round each frame independently.
    const uint32_t scene_tick=walker_ticks(now_ms);
    if(riding){
        auto &w=storage->walk;auto &c=storage->camera;
        const auto old=w.v(0xb0);
        auto lift=[&](auto &pos){
            pos.x+=seat[0]-old.x;pos.y+=seat[1]-old.y;pos.z+=seat[2]-old.z;
        };
        lift(c.current.position);lift(c.committed.position);
        w.setv(0xb0,{seat[0],seat[1],seat[2]});
        w.setv(0xc8,{0,0,0});w.setv(0xd4,{0,0,0});
        w.setf(0xfc,seat[1]);w.set(0x100,0);w.set(0xf8,1);
        // Advance the ride's clock alongside the platform. No gravity or
        // ground sweep on top of the server's fixed deck position.
        r::clear(w);r::set_time(w,0xa8,scene_tick);r::commit(w);
    }
    const auto a=storage->walk.v(0xb0);
    const float at[3]={a.x,a.y,a.z};
    if(!media_around(at))return 2;
    std::memset(out,0,sizeof *out);
    const bool live=pad&&pad->valid;
    const Bytes b=live ? live_bytes(*pad) : Bytes{128,128,128,128,0};
    p::Intent intent{p::scale_stick(b.forward),p::scale_stick(b.side),p::scale_stick(b.orbit),p::scale_stick(b.pitch),0,0,b.walk_only!=0,false};
    guide(intent);
    p::Controls controls{1,0,1,static_cast<uint8_t>((guide_mode&WALK_INVERTED)!=0)};InputObserver observer;Before before;
    const std::int64_t now=std::int64_t(scene_tick);
    auto& w=storage->walk;auto& c=storage->camera;auto& s=*session;
    const Profile before_profile=s.culled.profile;const unsigned long long t0=ticks();
    const auto result=ri::advance(w,c,s.rates,controls,intent,s.view,now,now,s.rules,s.work,s.wi,s.queries,s.effects,s.ci,before,observer);
    const unsigned long long update_cycles=ticks()-t0;const Profile& pf=s.culled.profile;
    out->select_calls=pf.select_calls-before_profile.select_calls;out->query_calls=pf.query_calls-before_profile.query_calls;out->init_calls=pf.init_calls-before_profile.init_calls;
    out->select_kcycles=std::uint32_t((pf.select_cycles-before_profile.select_cycles)/1000);out->query_kcycles=std::uint32_t((pf.query_cycles-before_profile.query_cycles)/1000);
    out->init_kcycles=std::uint32_t((pf.init_cycles-before_profile.init_cycles)/1000);out->update_kcycles=std::uint32_t(update_cycles/1000);
    const bool complete=result.routing==p::Completion::Complete&&result.process_called&&result.frame.supported&&result.frame.selected_view.valid;
    out->frame=frame_index;out->walk_steps=result.frame.walk.steps;out->camera_steps=result.frame.camera_steps;
    out->locomotion=w.u(0x100);
    out->pitch=w.f(0xc0);
    out->floor=w.f(0xfc);out->target_heading=w.f(0x108);
    for(unsigned j=0;j<3;j++){out->angular[j]=w.f(0xd4+4*j);out->torque[j]=w.f(0xec+4*j);}
    out->forward_byte=b.forward;out->side_byte=b.side;out->orbit_byte=b.orbit;out->pitch_byte=b.pitch;out->walk_only=b.walk_only;out->pad_live=live;
    const auto anchor=w.v(0xb0);out->walker[0]=anchor.x;out->walker[1]=anchor.y;out->walker[2]=anchor.z;out->walker_heading=w.f(0xbc);
    out->walk_flags=w.u(0xf8);const auto vel=w.v(0xc8),frc=w.v(0xe0);out->velocity[0]=vel.x;out->velocity[1]=vel.y;out->velocity[2]=vel.z;out->force[0]=frc.x;out->force[1]=frc.y;out->force[2]=frc.z;
    out->move_calls=s.work.move_calls;out->move_failures=s.work.original_move_failures;out->body_queries=s.work.body_queries;
    if(complete){
        const auto& v=result.frame.selected_view;
        const ct::Vec3 origin{v.view_origin.x,v.view_origin.y,v.view_origin.z},direction{v.view_direction.x,v.view_direction.y,v.view_direction.z};
        ct::CameraPrefix prefix;ct::Axes axes;pj::Matrix view,projection,combined;
        const bool axes_ok=make_view(prefix,origin,direction,axes);
        const bool proj_ok=pj::init_projection(projection,55.0f,EQOAX_FIELD_ASPECT,0.1f,v.selected_projection.far_value);
        if(axes_ok&&proj_ok){
            for(unsigned i=0;i<16;++i)view.words[i]=prefix.words[0x30/4+i];
            pj::multiply(combined,view,projection);
            std::memcpy(last_view,view.words,64);std::memcpy(last_projection,projection.words,64);std::memcpy(last_combined,combined.words,64);
            last_origin[0]=origin.x;last_origin[1]=origin.y;last_origin[2]=origin.z;last_direction[0]=direction.x;last_direction[1]=direction.y;last_direction[2]=direction.z;
            s.view={direction.x,0,direction.z};have_camera=true;out->supported=1;
        } else {++failures;out->boundary=axes_ok?"projection arguments rejected":"camera axes rejected";}
    } else {
        ++failures;
        out->boundary=result.frame.boundary?result.frame.boundary:result.routing==p::Completion::UnsupportedInput?"unsupported input":result.routing==p::Completion::UnsupportedService?"unsupported service":result.routing==p::Completion::UnsupportedCommand?"unsupported command":"view selection invalid";
    }
    out->failures=failures;out->near_value=0.1f;out->far_value=complete?result.frame.selected_view.selected_projection.far_value:0;
    if(have_camera){
        for(unsigned i=0;i<16;++i){out->view[i]=h::number(last_view[i]);out->projection[i]=h::number(last_projection[i]);out->combined[i]=h::number(last_combined[i]);}
        std::memcpy(out->camera_origin,last_origin,12);std::memcpy(out->camera_direction,last_direction,12);
        camera_range(out,s.effects.world_id);
    }
    ++frame_index;return 0;
}
