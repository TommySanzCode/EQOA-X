// RWL1 bridge: the sealed mode-3 input/room/camera update in original room 206,
// then the original camera axes/view transform and the original projection
// words for the renderer. Live pad mapping, the autopilot script, blocking,
// effects and the far distance are authored diagnostic inputs, not recovered
// original behavior.
#include "walk_bridge.hpp"
#include "inputs.hpp"
#include "projection.hpp"
#include "../room_input_mode3/update.hpp"
#include "../environment_scene/environment.hpp"
#include "../movement_commit/static_scene.hpp"
#include "../camera_transform/transform.hpp"
#include <cstring>
#include <new>
namespace {
namespace env=eqoa_environment;namespace p=eqoa_player_input;namespace r=eqoa_room_update;namespace ri=eqoa_room_input_mode3;
namespace h=eqoa_heading_math;namespace ct=eqoa_camera_transform;namespace pj=eqoa_room_walk_projection;
constexpr unsigned kSnapshotCount=8;
constexpr uint32_t kSnapshotFrames[kSnapshotCount]={30,180,360,540,720,900,1080,1200};
constexpr uint32_t kAutopilotFrames=1200;
constexpr uint32_t kSnapshotWords=1+104+20+20+3+3+3+16+16+16+8;
struct Effects {
    r::Call update(float){return {true,0};}
    r::EffectResult apply(r::camera::Vec3 origin,r::camera::Vec3 direction){return {true,origin,direction};}
    r::FarResult far(r::camera::Vec3){return {true,200};}
};
struct Blocking {p::Call blocked(p::Walk&,p::CameraInput&,p::Controls&){return {true,0};}};
struct InputObserver {unsigned count=0;void operator()(std::uint32_t,float,float){++count;}};
struct Before {unsigned count=0;void operator()(const p::Walk&,const p::CameraInput&,const p::Controls&,int){++count;}};
// Authored conservative prefilter around the sealed sphere sweep: a triangle whose axis-aligned box does not meet
// the sweep segment's box expanded by the radius (plus a fixed margin) cannot contribute any face, edge or vertex
// feature, so passing only the remaining triangles in their original order leaves the sealed query result unchanged.
// Overflowing candidate sets fall back to the full array. Cell boxes come from the packed per-cell triangle counts.
struct Box {float lo[3],hi[3];};
// The sealed sphere sweep accepts at most 32,767 triangles per call; every call below receives a selected subset of at
// most that many. A selection that would exceed it is reported as unsupported (a diagnostic boundary), never truncated.
constexpr unsigned kScratchTriangles=32767;
constexpr std::size_t kOverflow=~std::size_t(0);
constexpr float kCullMargin=0.5f;
// Authored profiling: x86 time-stamp counter deltas accumulated per category (diagnostic only, never in snapshots).
inline unsigned long long ticks(){return __builtin_ia32_rdtsc();}
struct Profile {unsigned long long select_cycles=0,query_cycles=0,init_cycles=0;unsigned select_calls=0,query_calls=0,init_calls=0;};
struct Culled {
    const eqoa_sphere::Triangle* triangles;std::size_t count;const Box* boxes;const Box* cells;const unsigned* cell_first;const unsigned* cell_count;unsigned cell_total;
    eqoa_sphere::Triangle* scratch;eqoa_sphere::Triangle* reference;unsigned overflows=0;
    // The sealed provider validates every triangle of the array handed to each call. The packed array never changes after
    // rwl_initialize, so that validation is performed once there and its answer reused by every sweep initialization.
    bool all_valid=false;Profile profile{};
    static bool meets(const Box& a,const Box& b){return a.lo[0]<=b.hi[0]&&b.lo[0]<=a.hi[0]&&a.lo[1]<=b.hi[1]&&b.lo[1]<=a.hi[1]&&a.lo[2]<=b.hi[2]&&b.lo[2]<=a.hi[2];}
    static Box sweep_box(float sx,float sy,float sz,float ex,float ey,float ez,float radius){
        const float expand=(radius<0?-radius:radius)+kCullMargin;
        return {{(sx<ex?sx:ex)-expand,(sy<ey?sy:ey)-expand,(sz<ez?sz:ez)-expand},{(sx>ex?sx:ex)+expand,(sy>ey?sy:ey)+expand,(sz>ez?sz:ez)+expand}};
    }
    void validate(){
        all_valid=count==0||triangles!=nullptr;
        for(std::size_t i=0;all_valid&&i<count;++i)if(!eqoa_sphere::valid(triangles[i].a)||!eqoa_sphere::valid(triangles[i].b)||!eqoa_sphere::valid(triangles[i].c))all_valid=false;
    }
    // Cell box, then triangle box: returns the candidate count copied into scratch, or kOverflow.
    std::size_t select(float sx,float sy,float sz,float ex,float ey,float ez,float radius,const eqoa_sphere::Triangle*& out){
        const unsigned long long t0=ticks();++profile.select_calls;
        const Box sweep=sweep_box(sx,sy,sz,ex,ey,ez,radius);std::size_t n=0;
        for(unsigned c=0;c<cell_total;++c){
            if(!meets(cells[c],sweep))continue;
            for(unsigned i=cell_first[c];i<cell_first[c]+cell_count[c];++i){
                if(!meets(boxes[i],sweep))continue;
                if(n==kScratchTriangles){++overflows;out=nullptr;profile.select_cycles+=ticks()-t0;return kOverflow;}
                scratch[n++]=triangles[i];
            }
        }
        out=scratch;profile.select_cycles+=ticks()-t0;return n;
    }
    // Cell box only (every triangle of each meeting cell, original order): the self-test reference set.
    std::size_t select_cells(float sx,float sy,float sz,float ex,float ey,float ez,float radius,const eqoa_sphere::Triangle*& out){
        const Box sweep=sweep_box(sx,sy,sz,ex,ey,ez,radius);std::size_t n=0;
        for(unsigned c=0;c<cell_total;++c){
            if(!meets(cells[c],sweep))continue;
            if(n+cell_count[c]>kScratchTriangles){out=nullptr;return kOverflow;}
            for(unsigned i=cell_first[c];i<cell_first[c]+cell_count[c];++i)reference[n++]=triangles[i];
        }
        out=reference;return n;
    }
};
// The sealed TerrainProvider (movement_fit/terrain_fit.hpp) and StaticScene/StaticCameraQuery adapters, repeated here
// with the prefilter in front of the same sealed query routines; every other line is unchanged.
struct CulledTerrain {
    Culled& culled;
    eqoa_movement_fit::Call init(eqoa_movement_fit::Sphere& q,eqoa_movement_fit::Vec3 start,eqoa_movement_fit::Vec3 end,float radius){
        const auto checked=eqoa_sphere::initialize(eqoa_terrain_retry::sphere(start),eqoa_terrain_retry::sphere(end),radius);
        // The sealed provider's 32,767 cap applies to the array handed to each sealed call; here that array is the selection.
        // The per-triangle validity of the unchanging packed array was established once in rwl_initialize (Culled::validate).
        const unsigned long long t0=ticks();++culled.profile.init_calls;
        if(!checked.valid_input||!culled.all_valid){culled.profile.init_cycles+=ticks()-t0;return {false,0};}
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
        const eqoa_sphere::Triangle* set;const std::size_t n=culled.select(q.start.x,q.start.y,q.start.z,q.end.x,q.end.y,q.end.z,q.radius,set);
        ++calls;if(n==kOverflow)return false;
        const unsigned long long t0=ticks();++culled.profile.query_calls;
        const auto res=eqoa_sphere::query({q.start.x,q.start.y,q.start.z},{q.end.x,q.end.y,q.end.z},q.radius,set,n);culled.profile.query_cycles+=ticks()-t0;
        if(res.accepted_this_call)++hits;reply={res.accepted_this_call?1:0,res.t};return res.valid_input;
    }
};
struct Storage {
    env::Node world_nodes[rwl_world_nodes];std::int32_t world_leaves[rwl_world_leaves];
    env::Node zone0_nodes[rwl_zone0_nodes];env::Leaf zone0_leaves[rwl_zone0_leaves];
    env::Node zone1_nodes[rwl_zone1_nodes];env::Leaf zone1_leaves[rwl_zone1_leaves];
    eqoa_sphere::Triangle triangles[rwl_triangle_count];env::Zone zones[2];env::World world;
    Box boxes[rwl_triangle_count];Box cell_boxes[rwl_cell_count];unsigned cell_first[rwl_cell_count];
    eqoa_sphere::Triangle scratch[kScratchTriangles];eqoa_sphere::Triangle reference[kScratchTriangles];
    p::Walk walk;r::Camera camera;
    alignas(16) std::uint32_t snapshots[kSnapshotCount][kSnapshotWords];
};
using Scene=CulledScene;
struct Session {
    env::Provider environment;Effects effects;Blocking blocking;h::Runtime runtime{1,71,0};ri::Rules<Blocking> rules;
    Culled culled;Scene scene;r::NativeWork<Scene> work;CulledCameraQuery queries;r::IgnoreEvents wi;r::IgnoreCameraEvents ci;ri::Rates rates{1,2};
    p::Vec3 view{0,0,-1};
    explicit Session(Storage& s):environment{s.world},rules{blocking,runtime},
        culled{s.triangles,rwl_triangle_count,s.boxes,s.cell_boxes,s.cell_first,rwl_cell_triangles,rwl_cell_count,s.scratch,s.reference},
        scene{{culled},environment},work{scene,{0,-19.6f,0},{0,-1,0}},queries{culled}{}
};
void build_boxes(Storage& s){
    unsigned first=0;
    for(unsigned c=0;c<rwl_cell_count;++c){
        s.cell_first[c]=first;Box cell{{1e30f,1e30f,1e30f},{-1e30f,-1e30f,-1e30f}};
        for(unsigned i=first;i<first+rwl_cell_triangles[c];++i){
            const auto& t=s.triangles[i];const float xs[3]={t.a.x,t.b.x,t.c.x},ys[3]={t.a.y,t.b.y,t.c.y},zs[3]={t.a.z,t.b.z,t.c.z};
            Box b{{xs[0],ys[0],zs[0]},{xs[0],ys[0],zs[0]}};
            for(unsigned k=1;k<3;++k){b.lo[0]=xs[k]<b.lo[0]?xs[k]:b.lo[0];b.hi[0]=xs[k]>b.hi[0]?xs[k]:b.hi[0];b.lo[1]=ys[k]<b.lo[1]?ys[k]:b.lo[1];b.hi[1]=ys[k]>b.hi[1]?ys[k]:b.hi[1];b.lo[2]=zs[k]<b.lo[2]?zs[k]:b.lo[2];b.hi[2]=zs[k]>b.hi[2]?zs[k]:b.hi[2];}
            s.boxes[i]=b;
            for(unsigned k=0;k<3;++k){cell.lo[k]=b.lo[k]<cell.lo[k]?b.lo[k]:cell.lo[k];cell.hi[k]=b.hi[k]>cell.hi[k]?b.hi[k]:cell.hi[k];}
        }
        s.cell_boxes[c]=cell;first+=rwl_cell_triangles[c];
    }
}
alignas(16) unsigned char arena[rwl_arena_bytes];
static_assert(sizeof(Storage)+sizeof(Session)<=rwl_arena_bytes&&sizeof(eqoa_sphere::Triangle)==48,"owned arena layout");
Storage* storage=nullptr;Session* session=nullptr;bool ready=false;
std::uint32_t frame_index=0,failures=0,snapshots_done=0,autopilot=1,autopilot_step=0,pad_seen=0,last_buttons=0;
std::uint32_t last_view[16],last_projection[16],last_combined[16];float last_origin[3],last_direction[3];bool have_camera=false;
void copy(void* dest,unsigned& offset,unsigned bytes){std::memcpy(dest,rwl_assets+offset,bytes);offset+=bytes;}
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
// Authored initial placement in original room 206 (zone 0 leaf 218, flags 0):
// the walker anchor rests on the recovered 22.6875 floor of the east corridor.
bool initial(p::Walk& w,r::Camera& c){
    w=p::Walk{};c=r::Camera{};
    init_parms(w);w.set(0xf8,1);w.set(0x180,1);
    w.setv(0xb0,{5460,22.6875f,5283});w.setf(0xfc,22.6875f);r::commit(w);
    init_intermediate(w);
    const auto d=r::orient::update_directions({0,0,0});if(!d.valid)return false;
    w.setv(0x74,r::move_vector(d.horizontal));w.setv(0x80,r::move_vector(d.side));w.setv(0x8c,r::move_vector(d.forward));w.setv(0x98,r::move_vector(d.vertical));w.set(0x118,0);
    // Original VIWalkCamera::Init (CLIENT 0x89e390) configuration words, mapped through the recovered camera notes:
    // +0x248 direct enable, +0x24c/+0x278 heights, +0x258/+0x25c damping bases, +0x260/+0x264 distance limits,
    // +0x268/+0x26c pitches, +0x270 radius, +0x274 candidate height, +0x280/+0x284 transition rates, +0x288 contraction
    // threshold, +0x228 initial distance and +0x208 initial pitch (SetLocation). Mode 3 is the authored selection (the
    // initializer default is mode 0); the projection struct only carries the authored far fixture through the effects service.
    c.configuration.mode=3;c.configuration.direct_enabled=true;c.configuration.radius=h::number(0x3f000000);c.configuration.anchor_height=h::number(0x3f8ccccd);
    c.configuration.default_pitch=h::number(0x3f060a92);c.configuration.alternate_pitch=h::number(0x3f860a92);
    c.physics={h::number(0x3c23d70a),h::number(0x3c23d70a),h::number(0x3fc00000),h::number(0x41c80000),h::number(0x40400000),h::number(0x40490fdb),h::number(0x41bc0000),0};
    c.current.angles={0,h::number(0x3f060a92),0};c.current.radial={h::number(0x3fc00000),0,0};c.current.position={5460,22.6875f+1.85f,5283+1.3f};c.committed=c.current;
    c.view_height=h::number(0x3fd70a3d);c.look_height=h::number(0x3fd70a3d);c.projection={.1f,200,1.0471976f,4.0f/3};return true;
}
// Original InitCameraIntermediate gain arithmetic (CLIENT 0x89fb14..0x89fb2c): input gains +0x1f0/+0x1f4 from the
// +0x250/+0x254 speed parameters, the +0x258/+0x25c damping bases and the inherited 32 ms step, host powf substituted.
ri::Rates camera_gains(const p::Walk& w){
    const float y=float(w.i(0))*0.001f;const float fa=std::pow(h::number(0x3c23d70a),y),fr=std::pow(h::number(0x3c23d70a),y);
    const float angular=h::number(0x3fc90fdb),radial=h::number(0x413c0000);
    return {(angular-angular*fa)/(fa*y),(radial-radial*fr)/(fr*y)};
}
struct Bytes {std::uint32_t forward,side,orbit,pitch,walk_only;};
std::uint32_t axis_byte(std::int16_t v){return std::uint32_t((std::int32_t(v)+32768)>>8)&255u;}
// Authored pad mapping (not the original report construction). The guest SDL
// reports the XID stick with positive Y up (run rwl1_d_room_walk_live_01 showed
// a host "up" report arriving as forward byte 0), so stick up maps directly to
// the forward byte 255 that the sealed fixtures used for walking forward.
Bytes live_bytes(const RwlPad& pad){return {axis_byte(pad.ly),axis_byte(pad.lx),axis_byte(pad.rx),axis_byte(pad.ry),(pad.buttons&RWL_BUTTON_B)?1u:0u};}
// Authored autopilot script over 16 ms logical frames.
Bytes script_bytes(std::uint32_t f,std::uint32_t& step){
    if(f<60){step=0;return {128,128,128,128,0};}
    if(f<300){step=1;return {255,128,128,128,0};}
    if(f<420){step=2;return {128,128,192,128,0};}
    if(f<660){step=3;return {255,128,128,128,0};}
    if(f<780){step=4;return {128,0,128,128,0};}
    if(f<900){step=5;return {128,128,128,255,0};} // right-stick down: OrbitIn(-pitch) with pitch +1 pushes the orbit distance outward
    if(f<1020){step=6;return {0,128,128,128,0};}
    if(f<1140){step=7;return {128,128,64,128,1};}
    step=8;return {128,128,128,128,0};
}
void reset_view(){const auto& c=storage->camera;const auto a=storage->walk.v(0xb0);session->view={a.x-c.current.position.x,0,a.z-c.current.position.z};}
void snapshot(unsigned slot,const RwlFrame& out,const Bytes& b){
    std::uint32_t* w=storage->snapshots[slot];unsigned i=0;w[i++]=out.frame;
    std::memcpy(w+i,storage->walk.words,416);i+=104;std::memcpy(w+i,&storage->camera.current,80);i+=20;std::memcpy(w+i,&storage->camera.committed,80);i+=20;
    w[i++]=std::uint32_t(session->runtime.library_version);w[i++]=std::uint32_t(session->runtime.error_number);w[i++]=session->runtime.errno_calls;
    for(unsigned k=0;k<3;++k)w[i++]=h::bits(out.camera_origin[k]);
    for(unsigned k=0;k<3;++k)w[i++]=h::bits(out.camera_direction[k]);
    for(unsigned k=0;k<16;++k)w[i++]=h::bits(out.view[k]);
    for(unsigned k=0;k<16;++k)w[i++]=h::bits(out.projection[k]);
    for(unsigned k=0;k<16;++k)w[i++]=h::bits(out.combined[k]);
    w[i++]=b.forward;w[i++]=b.side;w[i++]=b.orbit;w[i++]=b.pitch;w[i++]=b.walk_only;w[i++]=out.supported;w[i++]=out.walk_steps;w[i++]=out.camera_steps;
}
}
extern "C" uint32_t rwl_initialize(void){
    if(ready)return 0;
    storage=new(arena)Storage{};unsigned off=0;
    copy(storage->world_nodes,off,sizeof storage->world_nodes);copy(storage->world_leaves,off,sizeof storage->world_leaves);
    copy(storage->zone0_nodes,off,sizeof storage->zone0_nodes);copy(storage->zone0_leaves,off,sizeof storage->zone0_leaves);
    copy(storage->zone1_nodes,off,sizeof storage->zone1_nodes);copy(storage->zone1_leaves,off,sizeof storage->zone1_leaves);
    copy(storage->triangles,off,sizeof storage->triangles);if(off!=rwl_asset_bytes)return 2;
    {unsigned total=0;for(unsigned c=0;c<rwl_cell_count;++c)total+=rwl_cell_triangles[c];if(total!=rwl_triangle_count)return 5;}
    build_boxes(*storage);
    storage->zones[0]={storage->zone0_nodes,rwl_zone0_nodes,storage->zone0_leaves,rwl_zone0_leaves};storage->zones[1]={storage->zone1_nodes,rwl_zone1_nodes,storage->zone1_leaves,rwl_zone1_leaves};
    storage->world={storage->world_nodes,rwl_world_nodes,storage->world_leaves,rwl_world_leaves,storage->zones,2};
    if(!initial(storage->walk,storage->camera))return 3;
    const auto start=env::locate(storage->world,{5460,22.6875f,5283});if(!start.supported||start.room!=206||start.flags!=0)return 4;
    session=new(arena+sizeof(Storage))Session{*storage};session->culled.validate();session->rates=camera_gains(storage->walk);reset_view();
    frame_index=failures=snapshots_done=autopilot_step=pad_seen=last_buttons=0;autopilot=1;have_camera=false;ready=true;return 0;
}
extern "C" uint32_t rwl_frame(const RwlPad* pad,uint32_t now_ms,RwlFrame* out){
    if(!ready||!out)return 1;
    std::memset(out,0,sizeof *out);
    const bool live=pad&&pad->valid;const std::uint32_t buttons=live?pad->buttons:0;
    if(live&&!pad_seen){pad_seen=1;autopilot=0;}
    if((buttons&RWL_BUTTON_Y)&&!(last_buttons&RWL_BUTTON_Y))autopilot=!autopilot;
    if((buttons&RWL_BUTTON_X)&&!(last_buttons&RWL_BUTTON_X)){initial(storage->walk,storage->camera);session->rates=camera_gains(storage->walk);reset_view();}
    last_buttons=buttons;
    std::uint32_t step=0;const Bytes b=autopilot||!live?script_bytes(frame_index,step):live_bytes(*pad);autopilot_step=autopilot?step:0;
    const p::Intent intent{p::scale_stick(b.forward),p::scale_stick(b.side),p::scale_stick(b.orbit),p::scale_stick(b.pitch),0,0,b.walk_only!=0,false};
    p::Controls controls{1,0,1,0};InputObserver observer;Before before;
    const std::int64_t now=autopilot?std::int64_t(frame_index+1)*16:std::int64_t(now_ms);
    auto& w=storage->walk;auto& c=storage->camera;auto& s=*session;
    const Profile before_profile=s.culled.profile;const unsigned long long t0=ticks();
    const auto result=ri::advance(w,c,s.rates,controls,intent,s.view,now,now,s.rules,s.work,s.wi,s.queries,s.effects,s.ci,before,observer);
    const unsigned long long update_cycles=ticks()-t0;const Profile& pf=s.culled.profile;
    out->select_calls=pf.select_calls-before_profile.select_calls;out->query_calls=pf.query_calls-before_profile.query_calls;out->init_calls=pf.init_calls-before_profile.init_calls;
    out->select_kcycles=std::uint32_t((pf.select_cycles-before_profile.select_cycles)/1000);out->query_kcycles=std::uint32_t((pf.query_cycles-before_profile.query_cycles)/1000);
    out->init_kcycles=std::uint32_t((pf.init_cycles-before_profile.init_cycles)/1000);out->update_kcycles=std::uint32_t(update_cycles/1000);
    const bool complete=result.routing==p::Completion::Complete&&result.process_called&&result.frame.supported&&result.frame.selected_view.valid;
    out->frame=frame_index;out->autopilot=autopilot;out->autopilot_step=autopilot_step;out->walk_steps=result.frame.walk.steps;out->camera_steps=result.frame.camera_steps;
    out->forward_byte=b.forward;out->side_byte=b.side;out->orbit_byte=b.orbit;out->pitch_byte=b.pitch;out->walk_only=b.walk_only;out->pad_live=pad_seen;
    const auto anchor=w.v(0xb0);out->walker[0]=anchor.x;out->walker[1]=anchor.y;out->walker[2]=anchor.z;out->walker_heading=w.f(0xbc);
    out->walk_flags=w.u(0xf8);const auto vel=w.v(0xc8),frc=w.v(0xe0);out->velocity[0]=vel.x;out->velocity[1]=vel.y;out->velocity[2]=vel.z;out->force[0]=frc.x;out->force[1]=frc.y;out->force[2]=frc.z;
    out->move_calls=s.work.move_calls;out->move_failures=s.work.original_move_failures;out->body_queries=s.work.body_queries;
    if(complete){
        const auto& v=result.frame.selected_view;
        const ct::Vec3 origin{v.view_origin.x,v.view_origin.y,v.view_origin.z},direction{v.view_direction.x,v.view_direction.y,v.view_direction.z};
        ct::CameraPrefix prefix;ct::Axes axes;pj::Matrix view,projection,combined;
        const bool axes_ok=ct::calc_axes(prefix,direction,axes)&&ct::write_transform_prefix(prefix,origin,axes);
        const bool proj_ok=pj::init_projection(projection,55.0f,1.4285715f,0.1f,v.selected_projection.far_value);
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
    out->failures=failures;out->near_value=0.1f;out->far_value=200;
    if(have_camera){
        for(unsigned i=0;i<16;++i){out->view[i]=h::number(last_view[i]);out->projection[i]=h::number(last_projection[i]);out->combined[i]=h::number(last_combined[i]);}
        std::memcpy(out->camera_origin,last_origin,12);std::memcpy(out->camera_direction,last_direction,12);
    }
    if(autopilot)for(unsigned k=0;k<kSnapshotCount;++k)if(frame_index==kSnapshotFrames[k]&&snapshots_done==k){snapshot(k,*out,b);snapshots_done=k+1;}
    ++frame_index;return 0;
}
extern "C" uintptr_t rwl_arena(void){return reinterpret_cast<uintptr_t>(arena);}
extern "C" uint32_t rwl_arena_size(void){return rwl_arena_bytes;}
extern "C" const void* rwl_snapshots(void){return storage?storage->snapshots:nullptr;}
extern "C" uint32_t rwl_snapshot_bytes(void){return kSnapshotWords*4;}
extern "C" uint32_t rwl_snapshot_count(void){return kSnapshotCount;}
extern "C" uint32_t rwl_snapshots_done(void){return snapshots_done;}
extern "C" uint32_t rwl_autopilot_frames(void){return kAutopilotFrames;}
extern "C" uint32_t rwl_culling_overflows(void){return session?session->culled.overflows:0;}
// Deterministic pseudo-random sweeps over the packed cells: the per-triangle selection must give the sealed query the
// same answer as the cell-level selection (every triangle of each meeting cell). The cell-level selection equals the
// full array whenever the packed set fits one sealed call (the eighteen-cell build proved that against the full array);
// sweeps whose cell-level set exceeds one call are skipped and counted in overflow_count.
extern "C" uint32_t rwl_culling_selftest(uint32_t sweeps,uint32_t* candidate_total,uint32_t* overflow_count){
    if(!ready)return 0xffffffffu;
    std::uint32_t state=0x2545f491u;auto next=[&](){state=state*1664525u+1013904223u;return state;};
    auto uniform=[&](float lo,float hi){return lo+(hi-lo)*(float(next()>>8)/16777216.0f);};
    Box world{{1e30f,1e30f,1e30f},{-1e30f,-1e30f,-1e30f}};
    for(unsigned c=0;c<rwl_cell_count;++c)for(unsigned k=0;k<3;++k){world.lo[k]=storage->cell_boxes[c].lo[k]<world.lo[k]?storage->cell_boxes[c].lo[k]:world.lo[k];world.hi[k]=storage->cell_boxes[c].hi[k]>world.hi[k]?storage->cell_boxes[c].hi[k]:world.hi[k];}
    std::uint32_t mismatches=0,candidates=0,skipped=0;const unsigned before=session->culled.overflows;
    for(std::uint32_t i=0;i<sweeps;++i){
        eqoa_sphere::Vec3 s{uniform(world.lo[0]-2,world.hi[0]+2),uniform(world.lo[1]-2,world.hi[1]+2),uniform(world.lo[2]-2,world.hi[2]+2)};
        const float reach=(i%4==0)?0.5f:(i%4==1)?3.0f:(i%4==2)?12.0f:40.0f;
        eqoa_sphere::Vec3 e{s.x+uniform(-reach,reach),s.y+uniform(-reach,reach),s.z+uniform(-reach,reach)};
        const float radius=(i%3==0)?0.5f:(i%3==1)?0.6f:1.75f;
        const eqoa_sphere::Triangle* set;const std::size_t n=session->culled.select(s.x,s.y,s.z,e.x,e.y,e.z,radius,set);
        const eqoa_sphere::Triangle* ref;const std::size_t m=session->culled.select_cells(s.x,s.y,s.z,e.x,e.y,e.z,radius,ref);
        if(n==kOverflow||m==kOverflow){++skipped;continue;}
        candidates+=std::uint32_t(n);
        const auto full=(rwl_triangle_count<=32767u)?eqoa_sphere::query(s,e,radius,storage->triangles,rwl_triangle_count):eqoa_sphere::query(s,e,radius,ref,m);
        const auto part=eqoa_sphere::query(s,e,radius,set,n);
        const bool same=full.valid_input==part.valid_input&&full.accepted_this_call==part.accepted_this_call&&full.has_hit==part.has_hit&&full.seeded_hit==part.seeded_hit
            &&h::bits(full.t)==h::bits(part.t)&&h::bits(full.distance)==h::bits(part.distance)&&h::bits(full.center.x)==h::bits(part.center.x)&&h::bits(full.center.y)==h::bits(part.center.y)&&h::bits(full.center.z)==h::bits(part.center.z)
            &&h::bits(full.normal.x)==h::bits(part.normal.x)&&h::bits(full.normal.y)==h::bits(part.normal.y)&&h::bits(full.normal.z)==h::bits(part.normal.z)
            &&full.retained_tag==part.retained_tag&&full.owner_tag==part.owner_tag&&full.feature==part.feature;
        if(!same)++mismatches;
    }
    if(candidate_total)*candidate_total=candidates;if(overflow_count)*overflow_count=skipped+(session->culled.overflows-before);
    return mismatches;
}
