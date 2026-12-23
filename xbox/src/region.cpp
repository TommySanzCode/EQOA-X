// Stream the disc's world/zone BSP trees and room records on demand.
// The small Xbox working set is selected around the current eye and feet.
#include "region.hpp"
#include "npc_ground.hpp"
#include "world_ids.hpp"
#include "sight.hpp"
#include "shadow.hpp"
#include "occlusion.hpp"
#include "actor_cover.hpp"
#include "frustum.hpp"
#include "disk.hpp"
#include "mesh_stream.hpp"
#include "sky.h"
#include "effects.h"
#include "sound.h"
#include <cmath>
#include <cstdio>
#include <cstring>
namespace region {
namespace env=eqoa_environment;
using V=eqoa_sphere::Vec3;
using Triangle=eqoa_sphere::Triangle;
env::World world{};
namespace {
constexpr unsigned N=256,slots=8,maxroom=4096,maxplace=6144;
struct Detail {
    uint16_t range[3],count;
    struct Ref {unsigned offset,bytes;} mesh[2];
    // VIScene::RasterActor rejects equality at the final distance.
    // VILODSprite::Raster keeps equality at each intermediate level.
    int level(float distance2)const{
        if((count!=1&&count!=3)||distance2>=float(range[count-1])*range[count-1])return -1;
        if(count==1||distance2<=float(range[0])*range[0])return 0;
        return distance2<=float(range[1])*range[1]?1:2;
    }
};
static_assert(sizeof(Detail)==24);
struct Header {char tag[4];unsigned world,n,tree_bytes,models,textures,peak,big;};
struct Bounds {float lo[3],hi[3];};
struct ZoneInfo {Bounds bounds;unsigned at,bytes,tree_bytes,rooms,terrain,count;};
static_assert(sizeof(ZoneInfo)==48);
struct Object {Bounds bounds;float sine,cosine;};
// Borrow placement records only between media_render and the HUD for this
// frame. Remember the drawn LOD's key rather than a transient mesh pointer.
struct Blocker {
    const Place *place;
    const Object *object;
    unsigned at,bytes;
    const Mesh *cached()const{return media_cached_world(at,bytes);}
};
Blocker blockers[768];
face_groups::Cache local_faces;
occlusion::Map covers;
actor_cover::Field actor_field;
occlusion::WallCache walls;
struct Pending {
    Blocker model;
    float distance2;
};
Pending pending[2048];
unsigned blocker_count;
sight::Point forward;
struct Room {const unsigned char *data;unsigned length,version;};
struct Part {
    unsigned char *data;
    unsigned length;
    Object *objects;
    Room *rooms;
    int zone;
    const Place *places;
    const Detail *detail;
    // Room IDs rather than pointers survive compaction. The fixed list
    // bounds the extra work even when an unusual zone has many portals.
    uint16_t doors[64],door_count;
};
Header header;
Special specials[256];
unsigned special_count;
ZoneInfo listing[N];
alignas(16) unsigned char tree[65536];
env::Zone zones[N];
client::File index;
struct Parts {
    Part entries[slots];
    alignas(16) unsigned char storage[4608*1024];
};
Parts *bank;
extern "C" int reserve_region(){
    if(!bank)bank=static_cast<Parts*>(VirtualAlloc(nullptr,sizeof(Parts),
                                                  MEM_COMMIT|MEM_RESERVE,PAGE_READWRITE));
    return bank!=nullptr;
}
bool active;
int primary=-1;
float last[3];
unsigned active_count;
Part *order[slots];
float sq(float a){return a*a;}
unsigned word(const void *base,unsigned off){
    unsigned v;memcpy(&v,static_cast<const unsigned char*>(base)+off,4);return v;
}
float distance(const Bounds &b,const float *at){
    float d=0;
    for(int k=0;k<3;k++)d+=at[k]<b.lo[k]?sq(b.lo[k]-at[k]):at[k]>b.hi[k]?sq(at[k]-b.hi[k]):0;
    return d;
}
bool intersects(const Bounds &a,const Bounds &b){
    for(int i=0;i<3;i++)if(a.hi[i]<b.lo[i]||b.hi[i]<a.lo[i])return false;
    return true;
}
// A movement step can ask about the same few metres several times. Keep
// original placement indices, in zone and file order, across nearby queries.
// The final box, distance, room and LOD checks still run on every candidate.
// No cache owns pointers to geometry or to movable region storage.
struct Selection {
    unsigned first,end;
    const uint16_t *indices;
    unsigned id(unsigned j)const{return indices?indices[j]:j;}
};
template<unsigned capacity> struct Nearby {
    uint16_t ids[capacity],end[slots+1];
    Bounds covered;
    bool valid,overflow;
    template<class Include>
    void prepare(const Bounds &query,float margin,Include include){
        if(valid){
            bool within=true;
            for(unsigned a=0;a<3;a++){
                if(!(query.lo[a]>=covered.lo[a]&&query.hi[a]<=covered.hi[a]))within=false;
            }
            if(within)return;
        }
        for(unsigned a=0;a<3;a++){
            covered.lo[a]=query.lo[a]-margin;
            covered.hi[a]=query.hi[a]+margin;
        }
        valid=true;overflow=false;
        unsigned n=0;
        end[0]=0;
        for(unsigned i=0;i<active_count;i++){
            const Part &part=*order[i];
            const auto &info=listing[part.zone];
            for(unsigned k=0;k<info.count;k++){
                if(!include(part,k,covered))continue;
                if(n==capacity){overflow=true;return;}
                ids[n++]=uint16_t(k);
            }
            end[i+1]=uint16_t(n);
        }
    }
    Selection range(unsigned part,unsigned count,unsigned start=0)const{
        if(!valid||overflow)return {start,count,nullptr};
        return {end[part],end[part+1],ids};
    }
};
Nearby<8192> scenery;
struct RidgeView {
    float eye[3],cap,range,elevations[16];
    bool valid;
} ridge_view;
Nearby<1024> sweep;
Nearby<512> music_regions;
// World collision placements are immutable for the lifetime of a zone.
// Remember a small patch of transformed triangles per placement, including
// the original order, material and ordinal. No media pointer survives.
// Every reuse still checks the exact swept box. An incomplete list (either
// capacity limit or an early return) is never published.
struct FacePatch {
    static constexpr unsigned limit=128;
    unsigned zone,place,count;
    bool valid;
    Bounds bounds;
    Triangle faces[limit];
    bool matches(unsigned part,unsigned k,const Bounds &q)const{
        if(!valid||zone!=part||place!=k)return false;
        for(unsigned a=0;a<3;a++)
            if(!(q.lo[a]>=bounds.lo[a]&&q.hi[a]<=bounds.hi[a]))return false;
        return true;
    }
    void start(unsigned part,unsigned k,const Bounds &q){
        valid=false;zone=part;place=k;count=0;
        for(unsigned a=0;a<3;a++){
            bounds.lo[a]=q.lo[a]-1.5f;
            bounds.hi[a]=q.hi[a]+1.5f;
        }
    }
};
constexpr unsigned patch_slots=12;
FacePatch patches[patch_slots];
unsigned next_patch;
#ifdef TEST_REGION_STORAGE
unsigned patch_hits,patch_fills,patch_overflows;
uint64_t patch_visited,patch_saved;
#endif
bool outside_face(const Bounds &q,const V &a,const V &b,const V &c){
    auto reject=[&](float x,float y,float z,int j){
        return (x<q.lo[j]&&y<q.lo[j]&&z<q.lo[j])||
               (x>q.hi[j]&&y>q.hi[j]&&z>q.hi[j]);
    };
    return reject(a.x,b.x,c.x,0)||reject(a.y,b.y,c.y,1)||reject(a.z,b.z,c.z,2);
}
// Terrain rendering includes both windings of the water surface. Treating
// these as floors stops the walker's raised liquid probe above the water.
// Test the owning zone only, so a cached contact never depends on which
// neighbours happen to be loaded. Keep the face if either sample is unknown.
bool water_surface(const env::Zone &zone,const V &a,const V &b,const V &c){
    if(a.y!=b.y||a.y!=c.y||!zone.leaves||!zone.node_count)return false;
    const float x=(a.x+b.x+c.x)/3.f,z=(a.z+b.z+c.z)/3.f;
    // One packed terrain height increment covers the render/BSP rounding.
    constexpr float step=1.f/32;
    auto leaf=[&](float y){
        return env::find(zone.nodes,zone.node_count,zone.leaf_count,{x,y,z});
    };
    int below=leaf(a.y-step);
    if(below<0||!(zone.leaves[below].flags&1))return false;
    int above=leaf(a.y+step);
    return above>=0&&!(zone.leaves[above].flags&15);
}
void forget_selections(){
    for(auto &p:patches)p.valid=false;
    next_patch=0;
    ridge_view.valid=false;
    scenery.valid=sweep.valid=music_regions.valid=false;
}
void prepare_scenery(const float *eye,float range){
    Bounds query;
    for(unsigned a=0;a<3;a++)query.lo[a]=query.hi[a]=eye[a];
    // Cache the space the eye can move in, independently of fog range.
    // Reject only placements too far from every eye in this space. Keep
    // the original exact per-frame distances and LOD decisions below.
    static float reach;
    if(!scenery.valid||!(fabsf(range)<=reach)){
        scenery.valid=false;
        reach=fabsf(range)+4.f;
    }
    scenery.prepare(query,24.f,[](const Part &p,unsigned k,const Bounds &eyes){
        const Place &place=p.places[k];
        if(place.kind==0xb100)return true; // audio precedes range tests
        if(!place.bytes&&place.kind!=0xc100&&place.kind!=0xc300)return false;
        if(place.kind==1&&k>=listing[p.zone].terrain){
            const float nearest=distance(eyes,place.pos);
            if(p.detail){
                if(p.detail[k-listing[p.zone].terrain].level(nearest)<0)return false;
            }else if(nearest>=500*500)return false;
        }
        const Bounds &box=p.objects[k].bounds;
        float d=0;
        for(unsigned a=0;a<3;a++){
            if(box.lo[a]>box.hi[a])return true;
            if(eyes.hi[a]<box.lo[a])d+=sq(box.lo[a]-eyes.hi[a]);
            else if(eyes.lo[a]>box.hi[a])d+=sq(eyes.lo[a]-box.hi[a]);
        }
        return !(d>reach*reach);
    });
}
void prepare_sweep(const Bounds &query){
    sweep.prepare(query,6.f,[](const Part &part,unsigned k,const Bounds &bounds){
        return part.places[k].bytes&&intersects(bounds,part.objects[k].bounds);
    });
}
void prepare_music(){
    music_regions.prepare(Bounds{},0,[](const Part &p,unsigned k,const Bounds &){
        return k>=listing[p.zone].terrain&&p.places[k].kind==0x2e00;
    });
}
Object object(const Place &p){
    float scale=p.scale>0?p.scale:1;
    float c=cosf(p.yaw)*scale,s=sinf(p.yaw)*scale;
    Object o{{},s,c};
    for(unsigned j=0;j<3;j++){
        float a=j==0?c:j==1?scale:c, b=j==0?s:j==1?0:-s;
        unsigned k=2-j;
        o.bounds.lo[j]=p.pos[j]+a*(a>=0?p.low[j]:p.high[j])+b*(b>=0?p.low[k]:p.high[k]);
        o.bounds.hi[j]=p.pos[j]+a*(a>=0?p.high[j]:p.low[j])+b*(b>=0?p.high[k]:p.low[k]);
    }
    return o;
}
bool valid_tree(const unsigned char *p,unsigned n,unsigned leaf){
    if(n<8)return false;
    const unsigned nn=word(p,0),nl=word(p,4);
    return nn<=n/24&&nl<=n/leaf&&8+nn*24+nl*leaf<=n;
}
// The Homelands cell with the extra edge actors takes 656,568 bytes
// including its per-placement LOD records. fits_world still checks all eight
// allocations against the original shared 4,608 KiB pool.
constexpr unsigned raw_limit=644*1024;
unsigned align_bytes(unsigned n){return (n+15u)&~15u;}
// Eight independently sized blocks share one fixed reservation. All rooms
// and precomputed bounds stay with their zone. The largest eight in any
// supplied world fit together even if no two can be visited at once.
struct Layout {
    unsigned raw,objects,rooms,length;
    bool measure(const ZoneInfo &d){
        if(d.bytes>raw_limit||d.tree_bytes>d.bytes||d.rooms>maxroom||d.count>maxplace||
           d.terrain>d.count||d.count*sizeof(Place)>d.bytes-d.tree_bytes)return false;
        unsigned extra=header.tag[3]=='4'?(d.count-d.terrain)*sizeof(Detail):0;
        if(extra>raw_limit-d.bytes)return false;
        raw=d.bytes+extra;objects=align_bytes(raw);
        rooms=objects+d.count*sizeof(Object);
        length=align_bytes(rooms+d.rooms*sizeof(Room));
        return length!=0;
    }
};
bool fits_world(){
    unsigned largest[slots]={};
    for(unsigned j=0;j<header.n;j++){
        Layout l;
        if(!l.measure(listing[j]))return false;
        unsigned n=l.length;
        for(auto &v:largest)if(n>v){unsigned prior=v;v=n;n=prior;}
    }
    unsigned total=0;
    for(auto n:largest)total+=n;
    return total<=sizeof bank->storage;
}
void bind_part(Part &part,int id,unsigned char *data,const Layout &l){
    auto &d=listing[id];
    part.data=data;part.length=l.length;
    part.objects=reinterpret_cast<Object*>(data+l.objects);
    part.rooms=reinterpret_cast<Room*>(data+l.rooms);
    part.detail=l.raw>d.bytes?reinterpret_cast<const Detail*>(data+d.bytes):nullptr;
    part.places=reinterpret_cast<const Place*>(data+d.bytes-d.count*sizeof(Place));
    if(valid_tree(data,d.tree_bytes,8)){
        const unsigned nn=word(data,0),nl=word(data,4);
        zones[id]={reinterpret_cast<const env::Node*>(data+8),nn,
                   reinterpret_cast<const env::Leaf*>(data+8+nn*24),nl};
    }else zones[id]={};
}
// Only called while changing the resident set, before movement queries
// or drawing. Keep Part and order[] addresses stable. Prefer holes and
// compact only if no single free range fits the incoming zone.
unsigned char *allocate_part(unsigned bytes){
    Part *live[slots];unsigned count=0;
    for(auto &p:bank->entries)if(p.zone>=0){
        unsigned i=count++;
        while(i&&live[i-1]->data>p.data){live[i]=live[i-1];i--;}
        live[i]=&p;
    }
    auto *head=bank->storage,*end=head+sizeof bank->storage;
    for(unsigned i=0;i<count;i++){
        auto &p=*live[i];
        if(size_t(p.data-head)>=bytes)return head;
        head=p.data+p.length;
    }
    if(size_t(end-head)>=bytes)return head;
    head=bank->storage;
    for(unsigned i=0;i<count;i++){
        auto &p=*live[i];
        if(head!=p.data){
            auto *prior=p.data;
            Layout l;
            if(!l.measure(listing[p.zone])||l.length!=p.length)return nullptr;
            memmove(head,prior,p.length);
            bind_part(p,p.zone,head,l);
            for(unsigned k=0;k<listing[p.zone].rooms;k++){
                auto &room=p.rooms[k];
                room.data=head+(room.data-prior);
            }
        }
        head+=p.length;
    }
    return size_t(end-head)>=bytes?head:nullptr;
}
void index_doors(Part &part,unsigned rooms){
    part.door_count=0;
    unsigned n=0,num=0;
    bool indoor=false,outdoor=false;
    for(unsigned i=0;i<rooms;i++){
        const Room &room=part.rooms[i];
        if(room.version!=2||room.length<44)return;
        const bool outside=(word(room.data,8)&1)!=0;
        const unsigned links=word(room.data,36);
        if(!links)continue;
        if(n>=64||links>192-num)return;
        num+=links;
        unsigned pos=44;
        for(unsigned j=0;j<links;j++){
            if(pos+8>room.length)return;
            unsigned count=word(room.data,pos),to=word(room.data,pos+4);
            pos+=8;
            if(to>=rooms||count<3||count>16||count>(room.length-pos)/12)return;
            pos+=count*12;
        }
        if(pos!=room.length)return;
        part.doors[n++]=uint16_t(i);
        if(outside)outdoor=true;else indoor=true;
    }
    if(indoor&&outdoor)part.door_count=uint16_t(n);
}
bool enter(Part &part,int id){
    auto &d=listing[id];
    if(part.zone>=0)zones[part.zone]={};
    part.zone=-1;
    Layout l;
    if(!l.measure(d))return false;
    auto *data=allocate_part(l.length);
    if(!data||!index.read(d.at,data,l.raw))return false;
    bind_part(part,id,data,l);
    unsigned end=d.bytes-d.count*sizeof(Place),pos=d.tree_bytes;
    for(unsigned i=0;i<d.rooms;i++){
        if(pos+8>end){zones[id]={};return false;}
        unsigned v=word(data,pos),n=word(data,pos+4);
        pos+=8;
        if(n<12||n>end-pos){zones[id]={};return false;}
        part.rooms[i]={data+pos,n,v};pos+=n;
    }
    if(pos!=end){zones[id]={};return false;}
    for(unsigned i=0;i<d.count;i++)part.objects[i]=object(part.places[i]);
    index_doors(part,d.rooms);
    part.zone=id;
    return true;
}
int locate_zone(const float *p){
    int i=env::find(world.nodes,world.node_count,world.leaf_count,{p[0],p[1],p[2]});
    return i>=0?world.leaves[i]:-1;
}
unsigned flags(const Part &p,unsigned r){
    return r<listing[p.zone].rooms?word(p.rooms[r].data,8):0;
}
struct Window {float l,t,r,b;};
bool admit(const float *v,unsigned count,const float *m,const Window &from,Window &out){
    Window rect{};
    bool crossing=false,any=false;
    for(unsigned i=0;i<count;i++,v+=3){
        float w=v[0]*m[3]+v[1]*m[7]+v[2]*m[11]+m[15];
        if(w<=0.01f){crossing=true;continue;}
        float x=(v[0]*m[0]+v[1]*m[4]+v[2]*m[8]+m[12])/w;
        float y=(v[0]*m[1]+v[1]*m[5]+v[2]*m[9]+m[13])/w;
        if(!any){rect={x,y,x,y};any=true;continue;}
        rect.l=fminf(rect.l,x);rect.r=fmaxf(rect.r,x);rect.t=fminf(rect.t,y);rect.b=fmaxf(rect.b,y);
    }
    if(!any)return false;
    if(crossing){out=from;return true;}
    out={fmaxf(rect.l,from.l),fmaxf(rect.t,from.t),fminf(rect.r,from.r),fminf(rect.b,from.b)};
    return out.l<=out.r&&out.t<=out.b;
}
// Conservative screen windows preserve visibility at a portal crossing.
// Revisiting a room through a larger opening grows its visible region.
struct Visit {unsigned room;Window win;};
Visit queue[maxroom*2];
Window seen[maxroom];
// VIZone::RenderLeaf (008b0248) visits outdoor rooms directly. Interior
// objects are submitted through openings in RenderThroughPortals (008b12c0).
// Give each interior the union of ALL incoming openings, even from rooms
// that may not themselves be reachable. This deliberately overestimates
// visibility without increasing traversal depth or touching resident data.
// Leave the original inside-to-outside traversal and its window stack alone.
bool entrance(const float *v,unsigned n,const float *eye,const frustum::View &view,Window &out){
    Window full{-1.f,-view.limit_y,1.f,view.limit_y};
    float normal[3]={},delta[3]={};
    const float *last=v+3*(n-1);
    for(unsigned i=0;i<n;i++){
        const float *p=v+3*i;
        // CalcPortalPlane (008b5df0) uses this winding. Subtracting the
        // first vertex from the summed coordinate keeps remote rooms stable.
        for(unsigned j=0;j<3;j++){
            const unsigned a=(j+1)%3,b=(j+2)%3;
            normal[j]+=(p[a]-last[a])*((p[b]-v[b])+(last[b]-v[b]));
            delta[j]+=eye[j]-p[j];
        }
        last=p;
    }
    float side=0,margin=0;
    for(unsigned j=0;j<3;j++){
        side+=normal[j]*delta[j];margin+=fabsf(normal[j]);
    }
    // Near the plane (the disc uses .02), or for a degenerate doorway,
    // take the complete frustum. Preserve the 16-line viewport margins.
    margin*=n*.25f;
    if(side < -margin)return false;
    if(!(side>margin)){out=full;return true;}
    const float *m=view.matrix;
    for(unsigned i=0;i<n;i++){
        const float *p=v+3*i;
        const float z=p[0]*m[3]+p[1]*m[7]+p[2]*m[11]+m[15];
        if(!(z>1)){out=full;return true;}
    }
    // Include guard pixels and allow for differences in matrix order.
    full={-1.05f,-view.limit_y-.05f,1.05f,view.limit_y+.05f};
    if(!admit(v,n,m,full,out))return false;
    out.l-=.025f;out.r+=.025f;out.t-=.025f;out.b+=.025f;
    return true;
}
void outside_windows(const Part &p,const float *eye,const frustum::View &view){
    for(unsigned i=0;i<p.door_count;i++)seen[p.doors[i]]={1,1,-1,-1};
    for(unsigned i=0;i<p.door_count;i++){
        const Room &r=p.rooms[p.doors[i]];
        unsigned pos=44;
        for(unsigned left=word(r.data,36);left;left--){
            unsigned n=word(r.data,pos),dest=word(r.data,pos+4);
            const auto *vs=reinterpret_cast<const float*>(r.data+pos+8);
            pos+=8+n*12;
            if(flags(p,dest)&1)continue;
            Window a;
            if(!entrance(vs,n,eye,view,a))continue;
            auto &w=seen[dest];
            if(a.l<w.l)w.l=a.l;
            if(a.t<w.t)w.t=a.t;
            if(a.r>w.r)w.r=a.r;
            if(a.b>w.b)w.b=a.b;
        }
    }
}
bool behind_wall(const Room &room,const Window &w,const Bounds &box,const float *m){
    // Never exclude a prop reaching into the street or a wall forming
    // part of the exterior. The containing room is a v2 record.
    const auto *bounds=reinterpret_cast<const float*>(room.data+12);
    for(unsigned j=0;j<3;j++)
        if(!(box.lo[j]>bounds[j]+.05f&&box.hi[j]<bounds[3+j]-.05f))return false;
    if(w.l>w.r)return true;
    // Support point of the padded placement on each side of the opening.
    // Homogeneous comparisons also cover boxes straddling the eye.
    const float edge[]={w.l,w.r,w.t,w.b};
    for(unsigned i=0;i<4;i++){
        const float s=i&1?-1.f:1.f;
        unsigned k=i/2;
        float d=s*(m[12+k]-edge[i]*m[15]);
        for(unsigned j=0;j<3;j++){
            float q=s*(m[4*j+k]-edge[i]*m[4*j+3]);
            d+=q*(q<0?box.lo[j]-.25f:box.hi[j]+.25f);
        }
        if(d<-.05f)return true;
    }
    return false;
}
bool portals(const Part &p,int first,const frustum::View &view){
    const auto n=listing[p.zone].rooms;
    const float y=view.limit_y;
    if((unsigned)first>=n||flags(p,first)&1)return true;
    for(unsigned i=0;i<n;i++)seen[i]={1,y,-1,-y};
    unsigned tail=1;
    queue[0]={(unsigned)first,{-1,-y,1,y}};
    bool outdoors=false;
    for(unsigned i=0;i<tail;i++){
        const auto &v=queue[i];
        auto &w=seen[v.room];
        if(w.l<=v.win.l&&w.t<=v.win.t&&w.r>=v.win.r&&w.b>=v.win.b)continue;
        w={fminf(w.l,v.win.l),fminf(w.t,v.win.t),fmaxf(w.r,v.win.r),fmaxf(w.b,v.win.b)};
        const Room &r=p.rooms[v.room];
        unsigned at=r.version>=2?36:12;
        if(at+8>r.length)continue;
        unsigned num=word(r.data,at);at+=8;
        for(unsigned k=0;k<num&&at+8<=r.length;k++){
            unsigned count=word(r.data,at),dest=word(r.data,at+4);at+=r.version<2?12:8;
            if(at>r.length||count>(r.length-at)/12)break;
            const float *vs=reinterpret_cast<const float*>(r.data+at);at+=count*12;
            Window clipped;
            if(dest>=n||!admit(vs,count,view.matrix,w,clipped))continue;
            if(flags(p,dest)&1)outdoors=true;
            else if(tail<maxroom*2)queue[tail++]={dest,clipped};
            else return true;
        }
    }
    return outdoors;
}
}
extern "C" int media_room(const float *at,int *zone,uint32_t *mask){
    if(!active)return -1;
    auto loc=env::locate(world,{at[0],at[1],at[2]});
    if(zone)*zone=loc.zone;
    if(mask)*mask=loc.flags;
    return loc.supported?loc.room:-1;
}
extern "C" int media_around(const float *at){
    if(!active)return 0;
    int main=locate_zone(at);
    if((unsigned)main>=header.n)return 0;
    if(main==primary&&sq(last[0]-at[0])+sq(last[1]-at[1])+sq(last[2]-at[2])<64)return 1;
    // Pin the containing zone. Select nearby proxies by box distance and
    // preserve original zone order for the collision provider.
    unsigned wanted[slots]={unsigned(main)},n=1;
    float d[slots]={-1};
    for(unsigned z=0;z<header.n;z++){
        if((int)z==main)continue;
        float dist=distance(listing[z].bounds,at);
        if(dist>950*950)continue;
        unsigned i=n;
        while(i>1&&d[i-1]>dist)i--;
        if(i>=slots)continue;
        for(unsigned j=n<slots?n:slots-1;j>i;j--){wanted[j]=wanted[j-1];d[j]=d[j-1];}
        wanted[i]=z;d[i]=dist;if(n<slots)n++;
    }
    // The resident list is sorted by zone, regardless of proximity rank.
    // If the same set is still loaded no placement moved and each cached
    // query already checks its own coverage before reuse.
    if(n==active_count){
        unsigned found=0;
        for(unsigned j=0;j<n;j++)for(unsigned i=0;i<n;i++)
            if(order[i]->zone==int(wanted[j])){++found;break;}
        if(found==n){primary=main;memcpy(last,at,sizeof last);return 1;}
    }
    forget_selections();
    for(auto &p:bank->entries){
        bool keep=false;
        for(unsigned j=0;j<n;j++)if((int)wanted[j]==p.zone)keep=true;
        if(!keep&&p.zone>=0){zones[p.zone]={};p.zone=-1;}
    }
    active_count=0;
    for(unsigned j=0;j<n;j++){
        Part *owned=nullptr,*free_part=nullptr;
        for(auto &p:bank->entries){
            if(p.zone==(int)wanted[j])owned=&p;
            if(p.zone<0)free_part=&p;
        }
        if(!owned&&free_part&&enter(*free_part,wanted[j]))owned=free_part;
        if(!owned){if(!j)return 0;continue;}
        unsigned i=active_count++;
        while(i&&order[i-1]->zone>owned->zone){order[i]=order[i-1];--i;}
        order[i]=owned;
    }
    primary=main;memcpy(last,at,sizeof last);
    return 1;
}
extern "C" int media_open_world(unsigned id,const float *at){
    if(!area_id::stream(id))return 0;
    if(active&&header.world==id)return media_around(at);
    local_faces.reset();
    walls.reset();
    actor_field.cache.reset();
    forget_selections();
    active=false;active_count=0;primary=-1;
    memset(zones,0,sizeof zones);for(auto &p:bank->entries)p.zone=-1;
    char path[40];snprintf(path,sizeof path,"data\\w%u.idx",id);
    if(!index.open(path)||!index.read(0,&header,sizeof header)||
        (memcmp(header.tag,"XW04",4)&&memcmp(header.tag,"XW03",4))||header.world!=id||
        !header.n||header.n>N||header.tree_bytes>sizeof tree||!index.read(sizeof header,tree,header.tree_bytes)||
        !valid_tree(tree,header.tree_bytes,4)||!index.read(sizeof header+header.tree_bytes,listing,header.n*sizeof(ZoneInfo))||
        !fits_world()||!open_zone_assets(id))return 0;
    snprintf(path,sizeof path,"data\\w%u.evt",id);
    client::File fx{};
    special_count=0;
    if(fx.open(path)&&fx.bytes<=sizeof specials&&fx.read(0,specials,fx.bytes))special_count=fx.bytes/sizeof(Special);
    fx.close();
    effects_open(id);
    volumes_reset();
    unsigned nn=word(tree,0),nl=word(tree,4);
    world={reinterpret_cast<const env::Node*>(tree+8),nn,reinterpret_cast<const int32_t*>(tree+8+24*nn),nl,zones,header.n};
    active=true;
    return media_around(at);
}
extern "C" const Special *media_music(const float *at){
    if(!active)return nullptr;
    float best=0;
    const Special *music=nullptr;
    prepare_music();
    for(unsigned i=0;i<active_count;i++){
        const auto &part=*order[i];
        auto &info=listing[part.zone];
        const Selection list=music_regions.range(i,info.count,info.terrain);
        for(unsigned row=list.first;row<list.end;++row){
            const unsigned j=list.id(row);
            auto &p=part.places[j];
            if(p.kind!=0x2e00||p.offset>=special_count)continue;
            const auto &def=specials[p.offset];
            if(def.id!=p.id||def.audio.priority<0||def.audio.priority>2)continue;
            const auto &o=part.objects[j];
            const float sc=p.scale>0?p.scale:1;
            float x=(at[0]-p.pos[0])/sc,z=(at[2]-p.pos[2])/sc;
            float loc[]={(o.cosine*x-o.sine*z)/sc,(at[1]-p.pos[1])/sc,(o.sine*x+o.cosine*z)/sc};
            float d2=0;bool inside=true;
            for(int k=0;k<3;k++){
                if(loc[k]<p.low[k]||loc[k]>p.high[k])inside=false;
                d2+=sq(loc[k]-(p.low[k]+p.high[k])*0.5f);
            }
            if(!inside)continue;
            float score=1+def.audio.priority-sqrtf(d2)*0.0001f;
            if(score>best){music=&def;best=score;}
        }
    }
    return music;
}
static bool actor_hidden(const float *lo,const float *hi){
    if(!covers.enabled)return false;
    occlusion::Extent box;
    if(!covers.bounds(lo,hi,box))return false;
    if(box.near_z>covers.closest+.125f&&covers.hidden(box))return true;
    if(box.near_z<4.f)return false;
    // The original masks continue to decide static visibility. Spend
    // this extra work only on animated boxes. Never remove a blocker
    // used for aiming, name checks, shadows or surface contacts.
    if(!actor_field.ready){
        actor_field.ready=true;
        for(unsigned i=0;i<blocker_count&&actor_field.budget&&actor_field.count<actor_field.limit;i++){
            const auto &b=blockers[i];
            const auto &o=*b.object;
            if(o.bounds.hi[1]-o.bounds.lo[1]<4.f||b.bytes<2048||
               distance(o.bounds,actor_field.camera)>22*22)continue;
            // Only world-space room positions or normal rigid placements.
            const auto &p=*b.place;
            if(!p.kind&&(p.pos[0]||p.pos[1]||p.pos[2]||p.yaw||o.cosine!=1))continue;
            actor_field.add(covers,p,o.sine,o.cosine,b.cached(),b.at,b.bytes);
        }
    }
    if(lighting.clip_z>0&&box.near_z>lighting.clip_z)box.near_z=lighting.clip_z;
    return actor_field.hidden(box);
}
extern "C" int media_occluded(const float *lo,const float *hi){return actor_hidden(lo,hi);}
static bool visible_model(const Pending &candidate){
    const Bounds &box=candidate.model.object->bounds;
    return !(candidate.distance2>4&&covers.hidden(box.lo,box.hi));
}
// VIZone::RenderRoom queues a room's second pass. VIRaster::MaterialHasDepthSort
// uses the FIRST layer's blend mode for the whole material. In particular the
// blended detail coat on solid ground stays with the ground. VIScene::Render
// draws the queued room passes after opaque actors, in room submission order.
// Own the placement and just the referenced vertices. The next media_mesh()
// can overwrite the original and moving between zones can move placements.
namespace {
struct WaterRecord {Place place;Mesh mesh;};
alignas(16) unsigned char water_data[48*1024];
unsigned water_used;
unsigned water_size(const Mesh &m){
    return (sizeof(WaterRecord)+sizeof(PackedVertex)*m.vertices+
            sizeof(Surface)*m.passes+sizeof(uint16_t)*m.indices+15u)&~15u;
}
bool queue_water(Draw &d){
    const Mesh &m=*d.mesh;
    static uint16_t remap[4096];
    if(m.skinned||!m.passes||m.passes>64||m.vertices>4096)return false;
    const Surface *src=surfaces(&m);
    uint64_t mask=0;
    Mesh copy{};
    bool late=false;
    for(unsigned i=0;i<m.passes;i++){
        const Surface &s=src[i];
        if(!s.layer)late=s.blend!=0;
        else if(!i||src[i-1].material!=s.material)return false;
        if(!late)continue;
        if(s.first>m.indices||s.indices>m.indices-s.first||s.indices%3||
           s.indices>65535u-copy.indices)return false;
        mask|=uint64_t(1)<<i;
        copy.indices+=s.indices;
        ++copy.passes;
    }
    if(!copy.indices||water_size(copy)>sizeof water_data-water_used)return false;
    const uint16_t *ix=mesh_indices(&m);
    memset(remap,0,m.vertices*sizeof(uint16_t));
    for(unsigned i=0;i<m.passes;i++)if((mask>>i)&1u){
        const Surface &s=src[i];
        for(unsigned j=s.first;j<s.first+s.indices;j++){
            unsigned id=ix[j];
            if(id>=m.vertices)return false;
            if(!remap[id])remap[id]=++copy.vertices;
        }
    }
    // Commit only complete rooms. A full buffer falls back to drawing the
    // original mesh once, with every layer, without changing the cache.
    unsigned bytes=water_size(copy);
    if(bytes>sizeof water_data-water_used)return false;
    auto *record=reinterpret_cast<WaterRecord*>(water_data+water_used);
    record->place=*d.place;
    record->mesh=copy;
    auto *vertices=reinterpret_cast<PackedVertex*>(record+1);
    auto *layers=reinterpret_cast<Surface*>(vertices+copy.vertices);
    auto *indices=reinterpret_cast<uint16_t*>(layers+copy.passes);
    unsigned next=0;
    for(unsigned i=0;i<m.passes;i++)if((mask>>i)&1u){
        const Surface &s=src[i];
        *layers=s;
        (layers++)->first=next;
        for(unsigned j=s.first;j<s.first+s.indices;j++){
            unsigned id=ix[j],out=remap[id]-1;
            vertices[out]=*packed_at(&m,id);
            indices[next++]=out;
        }
    }
    water_used+=bytes;
    d.deferred=mask;
    return copy.passes==m.passes;
}
}
extern "C" void media_render_water(){
    for(unsigned pos=0;pos<water_used;){
        auto *r=reinterpret_cast<const WaterRecord*>(water_data+pos);
        Draw d{MEDIA_WORLD,&r->mesh,&r->place,nullptr,0,nullptr,0xffffffffu,nullptr,
               0,0,0,0,r->place.offset,0,nullptr,nullptr,0};
        draw_model(&d);
        pos+=water_size(r->mesh);
    }
#ifdef XBOX
    if(water_used)video_world_done();
#endif
    water_used=0;
}
static void submit_world(const Pending &pending_model,const Pending *end,const Pending *&checked_until){
    const auto &item=pending_model.model;
    const Place &p=*item.place;
    const Mesh *mesh=nullptr;
    // Each already checked item in this group was visible and uncached.
    if(&pending_model>=checked_until){
        if(!visible_model(pending_model))return;
        const auto *next=&pending_model+1;
        if(next!=end&&next->model.at-(item.at+item.bytes)<=mesh_stream::nearby&&!(mesh=item.cached())){
            checked_until=mesh_stream::limit(&pending_model,end,visible_model,mesh_stream::nearby);
            if(checked_until>next){
                const Blocker &last=checked_until[-1].model;
                media_prepare_world(item.at,last.at+last.bytes-item.at);
            }
        }
    }
    if(!mesh)mesh=media_mesh(MEDIA_WORLD,item.at,item.bytes);
    if(!mesh)return;
    Draw call{MEDIA_WORLD,mesh,&p,nullptr,0,nullptr,0xffffffffu,nullptr,0,0,0,0,item.at,0,nullptr,nullptr,0};
    if(p.kind||!queue_water(call))draw_model(&call);
    if(!mesh->skinned&&blocker_count<768&&pending_model.distance2<54*54)
        blockers[blocker_count++]=item;
}
static void flush_world(unsigned queued,unsigned load){
    // Avoid building extra masks in sparse views. Approximate cost with
    // bytes of visible geometry and a small allowance per placement.
    // Only add masks from already resident terrain. Preserve draw order.
    if(covers.enabled&&queued>=32&&load>=448*1024){
        const bool limited=load<768*1024;
        if(limited&&walls.project>320)walls.project=320;
        for(unsigned i=0;i<queued&&walls.project;++i){
            const Pending &v=pending[i];
            if(v.distance2>=(limited?48*48:80*80)||v.model.place->kind)continue;
            const auto &o=*v.model.object;
            if(o.bounds.hi[1]-o.bounds.lo[1]<=4.f)continue;
            const auto *mesh=v.model.cached();
            if(const auto *list=walls.find(mesh,v.model.at,v.model.bytes))
                covers.add(*v.model.place,mesh,o.sine,o.cosine,list);
        }
    }
    const Pending *checked_until=pending;
    for(unsigned i=0;i<queued;i++)submit_world(pending[i],pending+queued,checked_until);
}
// A new view can estimate its workload from the resident placement
// index. Keep its portals, LOD and frustum decisions identical to the
// draw pass. The estimate never emits audio or effects or opens a mesh.
template<bool estimate>
static unsigned visit_world(const float *eye,const float *m,float range){
    unsigned queued=0,load=0;
    if(!active)return 0;
    prepare_scenery(eye,range);
    const auto &view=frustum::camera(m,area_id::playable(header.world));
    int z=-1;int room=media_room(eye,&z,nullptr);
    bool outside=true,outdoor_eye=false;
    for(unsigned i=0;i<active_count;i++){
        Part &part=*order[i];
        if(part.zone==z){
            outdoor_eye=(flags(part,unsigned(room))&1)!=0;
            outside=portals(part,room,view);break;
        }
    }
    for(unsigned i=0;i<active_count;i++){
        const Part &part=*order[i];
        const auto &info=listing[part.zone];
        if(part.zone!=z&&!outside)continue;
        const Selection list=scenery.range(i,info.count);
        const bool check_doors=outdoor_eye&&part.zone==z&&part.door_count&&list.end>list.first;
        if(check_doors)outside_windows(part,eye,view);
        for(unsigned row=list.first;row<list.end;row++){
            const unsigned k=list.id(row);
            const Place &p=part.places[k];
            if(p.kind==0xb100){
                if(!estimate)sound_placed((part.zone<<20)^k,p.id,p.pos,p.scale);
                continue;
            }
            if(!outside&&p.room>=0&&(unsigned)p.room<info.rooms&&seen[p.room].l>seen[p.room].r)continue;
            const Bounds &box=part.objects[k].bounds;
            if(!estimate&&lighting.clip_z>0&&p.bytes&&view.beyond(box.lo,box.hi,lighting.clip_z))continue;
            // RasterActor tests a sprite's origin against its off distance.
            // Terrain belongs to rooms and has no such actor distance.
            unsigned at=p.offset,bytes=p.bytes;
            if(p.kind==1&&k>=info.terrain){
                float d=sq(p.pos[0]-eye[0])+sq(p.pos[1]-eye[1])+sq(p.pos[2]-eye[2]);
                if(part.detail){
                    auto &detail=part.detail[k-info.terrain];
                    int lod=detail.level(d);
                    if(lod<0)continue;
                    if(lod){at=detail.mesh[lod-1].offset;bytes=detail.mesh[lod-1].bytes;}
                }else if(d>=500*500)continue;
            }
            float distance2=distance(box,eye);
            if(distance2>range*range||!view.box(box.lo,box.hi))continue;
            if(check_doors&&p.kind==1&&p.bytes&&p.room>=0&&unsigned(p.room)<info.rooms&&
               !(flags(part,p.room)&1)&&word(part.rooms[p.room].data,36)&&
               behind_wall(part.rooms[p.room],seen[p.room],box,m))continue;
            if(estimate){
                if(p.bytes)load+=bytes+512;
                if(load>=2304*1024)return 2304*1024;
                continue;
            }
            if(!p.bytes){
                if(p.kind==0xc300&&p.offset<special_count&&specials[p.offset].id==p.id)
                    volumes_add(&p,&specials[p.offset],part.zone,k);
                if(p.kind==0xc100&&p.offset<special_count&&specials[p.offset].id==p.id&&
                   sq(p.pos[0]-eye[0])+sq(p.pos[1]-eye[1])+sq(p.pos[2]-eye[2])<=10000)
                    effects_emit(&p,&specials[p.offset],part.zone,k);
                continue;
            }
            const auto &o=part.objects[k];
            if(distance2<32*32&&p.kind==1&&covers.enabled){
                // Do not issue any extra disk reads for the occlusion test.
                // Newly streamed occluders become usable on the next frame.
                // A detailed prop like a chair can contain hundreds of
                // tiny faces. Keep drawing it, but only use substantial
                // silhouettes as candidate occluders.
                const float size2=sq(box.hi[0]-box.lo[0])+sq(box.hi[1]-box.lo[1])+sq(box.hi[2]-box.lo[2]);
                if(size2>distance2*.09f&&(bytes<6144||size2>=64.f))
                    covers.add(p,media_cached_world(at,bytes),o.sine,o.cosine);
            }
            if(queued==2048){
                flush_world(queued,load);
                queued=load=0;
            }
            load+=bytes+512;
            pending[queued++]={{&p,&o,at,bytes},distance2};
        }
    }
    if(!estimate)flush_world(queued,load);
    return load;
}
// The fog colour also appears on fully fogged triangles. Where high
// ground crosses the shortened range, blend the dome into that colour
// above the ordinary horizon. Use the active disc bounds, never a zone
// name, an extra geometry read or a second draw of the distant mountains.
extern "C" void media_horizon(const float *eye,float range){
    const float cap=lighting.clip_z;
    if(!active||!area_id::playable(header.world)||!(cap>0&&lighting.haze>0))return;
    // This profile is relative to world directions. Turning in place
    // can reuse it, but a move, a new range or a changed zone list cannot.
    auto &profile=ridge_view;
    if(profile.valid&&cap==profile.cap&&range==profile.range&&!memcmp(eye,profile.eye,12)){
        memcpy(lighting.horizon,profile.elevations,sizeof lighting.horizon);
        return;
    }
    memset(lighting.horizon,0,sizeof lighting.horizon);
    prepare_scenery(eye,range);
    // Equal steps in x/(x+z) per quadrant match the lookup in sky.h.
    static constexpr float axes[4][2]={{1,0},{.9486833f,.31622777f},
                                      {.70710678f,.70710678f},{.31622777f,.9486833f}};
    const float floor=28.f/cap;
    for(unsigned i=0;i<active_count;i++){
        const auto &part=*order[i];
        const auto &info=listing[part.zone];
        const Selection list=scenery.range(i,info.count);
        for(unsigned j=list.first;j<list.end;j++){
            unsigned k=list.id(j);
            if(k>=info.terrain)break;
            const auto &p=part.places[k];
            if(p.kind||!p.bytes)continue;
            const auto &b=part.objects[k].bounds;
            float up=b.hi[1]-eye[1];
            if(up<=24.f)continue;
            const float x=(b.hi[0]+b.lo[0])*.5f-eye[0],z=(b.hi[2]+b.lo[2])*.5f-eye[2];
            const float u=(b.hi[0]-b.lo[0])*.5f,v=(b.hi[2]-b.lo[2])*.5f;
            const float dist2=x*x+z*z,rad2=u*u+v*v;
            if(dist2>sq(range+u+v)||dist2<sq(fmaxf(0,cap*.7f-u-v)))continue;
            const float dist=sqrtf(dist2),radius=sqrtf(rad2);
            const float base_distance=fmaxf(cap,dist-radius);
            const float reach=dist+radius;
            if(reach<=cap*.70f||up<base_distance*floor*.7f)continue;
            const float slope=fminf(.62f,1.24f*up/sqrtf(up*up+base_distance*base_distance));
            if(!(slope>floor))continue;
            const float fade=fminf(1,(reach/cap-.70f)*3.33f);
            // Blend across neighbouring columns so a turn or edge of a
            // placement cannot switch the sky between two hard steps.
            const float spread=fmaxf(16,dist*.42f);
            const float inv=1/spread;
            float a=x,c=z;
            for(unsigned quad=0;quad<4;quad++){
                for(unsigned j=0;j<4;j++){
                    float &height=lighting.horizon[quad*4+j];
                    if(height>=slope)continue;
                    const float dot=a*axes[j][0]+c*axes[j][1];
                    if(dot+radius<=0)continue;
                    const float side=fabsf(a*axes[j][1]-c*axes[j][0]);
                    const float outside=fmaxf(0,side-radius);
                    if(outside>=spread)continue;
                    float t=fade*(1-outside*inv)*fminf(1,(dot+radius)*inv);
                    float h=floor+(slope-floor)*t;
                    if(h>height)height=h;
                }
                float save=a;a=c;c=-save;
            }
        }
    }
    memcpy(profile.eye,eye,12);
    memcpy(profile.elevations,lighting.horizon,sizeof lighting.horizon);
    profile.cap=cap;profile.range=range;profile.valid=true;
}
extern "C" unsigned media_entry_cost(const float *eye,const float *m,float range){
    if(!(range>160.f)||!active||!area_id::playable(header.world))return 0;
    return visit_world<true>(eye,m,range);
}
extern "C" void media_render(const float *eye,const float *m,float range){
    blocker_count=0;
    water_used=0;
    covers.reset(m,active&&area_id::playable(header.world));
    walls.begin();
    actor_field.begin();
    memcpy(actor_field.camera,eye,12);
    forward={m[3],m[7],m[11]};
    visit_world<false>(eye,m,range);
#ifdef XBOX
    video_world_done();
#endif
}
// Sample only geometry borrowed by this frame. Avoid starting a disk
// read or changing the walker's collision cache while an attack is drawing.
extern "C" float media_warning_surface(float x,float y,float z){
    sight::Segment ray{{x,y+4,z},{0,-8,0},0,1};
    float at=1;
    for(unsigned i=0;i<blocker_count;i++){
        const Object &o=*blockers[i].object;
        if(x<o.bounds.lo[0]||x>o.bounds.hi[0]||z<o.bounds.lo[2]||z>o.bounds.hi[2]||
            y+4<o.bounds.lo[1]||y-4>o.bounds.hi[1])continue;
        ray.local(*blockers[i].place,o.sine,o.cosine).solid(blockers[i].cached(),&at);
    }
    return at<1?y+4-at*8:y;
}
extern "C" int media_name_hidden(const float *eye,const float *head,const float *foot,float near_depth){
    // Check two heights so a low counter, railing or overhang can leave
    // a character visible. A cache miss permits the name without a seek.
    const auto feet=sight::point(foot),up=sight::sub(sight::point(head),feet);
    constexpr float heights[]={.79f,.51f};
    for(float height : heights){
        const auto end=sight::along(feet,up,height);
        const auto segment=sight::Segment::camera(sight::point(eye),end,forward,near_depth);
        if(!(segment.from<segment.to))return 0;
        // Most drawn placements lie outside this short sight line. Reject
        // them without per-axis divisions. Pad both ends for float rounding
        // and keep the exact slab and triangle tests for all nearby boxes.
        const float tip[]={end.x,end.y,end.z};
        Bounds span;
        for(int k=0;k<3;k++){
            span.lo[k]=(eye[k]<tip[k]?eye[k]:tip[k])-.125f;
            span.hi[k]=(eye[k]>tip[k]?eye[k]:tip[k])+.125f;
        }
        auto outside=[&](const Bounds &box){
            for(int k=0;k<3;k++){
                // The exact slab test can still handle reversed endpoints.
                // Never reject using an invalid axis from a placement.
                if(span.hi[k]<box.lo[k]||box.hi[k]<span.lo[k])return box.lo[k]<=box.hi[k];
            }
            return false;
        };
        bool hit=false;
        for(unsigned i=0;i<blocker_count;i++){
            const Object &o=*blockers[i].object;
            if(outside(o.bounds)||!segment.box(o.bounds.lo,o.bounds.hi))continue;
            const Place &p=*blockers[i].place;
            const Mesh *mesh=blockers[i].cached();
            const auto *groups=local_faces.find(mesh,blockers[i].at,blockers[i].bytes);
            if(segment.local(p,o.sine,o.cosine).solid(mesh,nullptr,groups)){hit=true;break;}
        }
        if(!hit)return 0;
    }
    return 1;
}
// Narrow the sweep to potentially contributing triangles. Keep their order
// and apply the very same placement and pretranslation as the renderer.
std::size_t select(float sx,float sy,float sz,float ex,float ey,float ez,float radius,
                   Triangle *out,std::size_t capacity,bool camera){
    const float r=fabsf(radius)+.5f;
    Bounds query{{fminf(sx,ex)-r,fminf(sy,ey)-r,fminf(sz,ez)-r},
                 {fmaxf(sx,ex)+r,fmaxf(sy,ey)+r,fmaxf(sz,ez)+r}};
    prepare_sweep(query);
    std::size_t n=0;
    for(unsigned i=0;i<active_count;i++){
        const Part &part=*order[i];const auto &info=listing[part.zone];
        if(!intersects(query,info.bounds)&&part.zone!=primary)continue;
        const Selection list=sweep.range(i,info.count);
        for(unsigned row=list.first;row<list.end;row++){
            const unsigned k=list.id(row);
            const Place &p=part.places[k];
            const Object &o=part.objects[k];
            if(!p.bytes||!intersects(query,o.bounds))continue;
            const auto *m=media_mesh(MEDIA_WORLD,p.offset,p.bytes);
            if(!m||m->skinned)continue;
            // Preserve all original media lookups, including LRU order.
            // The exhaustive path is also used by the desktop cross-check.
            FacePatch *patch=nullptr;
            if(!sweep.overflow){
                for(auto &entry:patches)if(entry.matches(part.zone,k,query)){
                    patch=&entry;
                    break;
                }
                if(patch){
#ifdef TEST_REGION_STORAGE
                    patch_hits++;
                    patch_visited+=patch->count;patch_saved+=m->indices/3;
#endif
                    for(unsigned j=0;j<patch->count;j++){
                        const auto &f=patch->faces[j];
                        if(outside_face(query,f.a,f.b,f.c))continue;
                        if(n==capacity)return ~std::size_t(0);
                        out[n++]=f;
                    }
                    continue;
                }
                patch=patches+next_patch;
                next_patch=(next_patch+1)%patch_slots;
                patch->start(part.zone,k,query);
#ifdef TEST_REGION_STORAGE
                patch_fills++;
#endif
            }
            const uint16_t *idx=mesh_indices(m);
            auto point=[&](unsigned j){
                const float *q=packed_at(m,j)->p;
                return V{p.pos[0]+o.cosine*q[0]+o.sine*q[2],p.pos[1]+(p.scale>0?p.scale:1)*q[1],
                         p.pos[2]-o.sine*q[0]+o.cosine*q[2]};
            };
            for(unsigned b=0;b<m->passes;b++){
                const Surface &s=surfaces(m)[b];
                if(s.layer||(s.lod!=255&&s.lod!=0)||s.first>m->indices||s.indices>m->indices-s.first)continue;
                const bool check_water=k<info.terrain&&p.kind==0&&s.blend==3;
                for(unsigned t=s.first;t+2<s.first+s.indices;t+=3){
                    if(idx[t]>=m->vertices||idx[t+1]>=m->vertices||idx[t+2]>=m->vertices)continue;
                    V a=point(idx[t]),b0=point(idx[t+1]),c=point(idx[t+2]);
                    // Exclude once, before the cache and the exhaustive path.
                    if(check_water&&water_surface(zones[part.zone],a,b0,c))continue;
                    if(patch){
                        if(outside_face(patch->bounds,a,b0,c))continue;
                        if(patch->count<FacePatch::limit){
                            patch->faces[patch->count++]={a,c,b0,static_cast<int16_t>(s.material),t/3,k};
                        }else{
                            patch=nullptr;
#ifdef TEST_REGION_STORAGE
                            patch_overflows++;
#endif
                        }
                    }
                    if(outside_face(query,a,b0,c))continue;
                    if(n==capacity)return ~std::size_t(0);
                    // The packed draw list winds the opposite way from the
                    // one-sided sweep at 0x008a7540, which uses (C-B)x(B-A).
                    out[n++]={a,c,b0,static_cast<int16_t>(s.material),t/3,k};
                }
            }
            if(patch)patch->valid=true;
        }
    }
    return n;
}
}


// Probe the same resident surfaces the scene submitted. Never seek or
// alter the walker's sweep caches while drawing the remote actors.
bool npc_ground::support(Contact &hit,V p){
    using namespace region;
    if(reuse(hit,p))return true;
    hit.valid=false;
    auto best=probe(p);
    if(!best.valid_input)return false;
    const float r=radius+.01f;
    const Bounds q{{p.x-r,p.y-reach-r,p.z-r},{p.x+r,p.y+reach+r,p.z+r}};
    for(unsigned i=0;i<blocker_count;i++){
        const Blocker &item=blockers[i];
        const Object &o=*item.object;
        const Bounds &b=o.bounds;
        if(b.lo[0]>q.hi[0]||b.hi[0]<q.lo[0]||b.lo[2]>q.hi[2]||b.hi[2]<q.lo[2]||
           b.lo[1]>q.hi[1]||b.hi[1]<q.lo[1])continue;
        const auto &obj=*item.place;
        if(obj.kind>1)continue;
        const auto *m=item.cached();
        if(!m||m->skinned)continue;
        const auto *idx=mesh_indices(m);
        const float z=obj.scale>0?obj.scale:1.f;
        bool aligned=z==1&&o.cosine==1&&o.sine==0;
        const auto *groups=aligned?local_faces.find(m,item.at,item.bytes):nullptr;
        const float lo[]={q.lo[0]-obj.pos[0],q.lo[1]-obj.pos[1],q.lo[2]-obj.pos[2]};
        const float hi[]={q.hi[0]-obj.pos[0],q.hi[1]-obj.pos[1],q.hi[2]-obj.pos[2]};
        auto relevant=[&](const face_groups::Bounds &bb){return bb.touches(lo,hi);};
        auto point=[&](unsigned j){
            auto v=packed_at(m,j)->p;
            return V{obj.pos[0]+o.cosine*v[0]+o.sine*v[2],obj.pos[1]+z*v[1],
                     obj.pos[2]-o.sine*v[0]+o.cosine*v[2]};
        };
        for(unsigned k=0;k<m->passes;k++){
            const Surface &s=surfaces(m)[k];
            if(s.layer||s.blend==3||(s.lod!=255&&s.lod)||s.first>m->indices||s.indices>m->indices-s.first)continue;
            if(obj.kind&&(s.alpha||s.blend))continue;
            face_groups::visit(s,groups,relevant,[&](unsigned j){
                if(idx[j]>=m->vertices||idx[j+1]>=m->vertices||idx[j+2]>=m->vertices)return false;
                Face f{point(idx[j]),point(idx[j+2]),point(idx[j+1]),(int16_t)s.material,j/3,i};
                if(outside_face(q,f.a,f.b,f.c))return false;
                auto attempt=best;
                if(eqoa_sphere::triangle(attempt,f)&&admissible(attempt,p.y,obj.kind!=0)){
                    best=attempt;hit.face=f;hit.prop=obj.kind!=0;hit.valid=true;
                }
                return false;
            });
        }
    }
    if(!hit.valid)return false;
    hit.height=eqoa_sphere::finish(best).center.y-radius;
    hit.normal=best.normal;
    hit.origin=hit.last=p;
    return true;
}

// The selected world mesh includes terrain and placed props. Only borrow
// its bytes if still resident. The depth test rejects occluded projections.
unsigned shadow::receive(const Footprint &box,ShadowTriangle *triangles){
    using namespace region;
    unsigned n=0;
    for(unsigned i=0;i<blocker_count;i++){
        const Object &o=*blockers[i].object;
        if(!box.query.touches(o.bounds.lo,o.bounds.hi))continue;
        const Place &p=*blockers[i].place;
        const auto *m=blockers[i].cached();
        if(!m||m->skinned)continue;
        const float scale=p.scale>0?p.scale:1;
        const uint16_t *idx=mesh_indices(m);
        const bool same=o.cosine==1&&o.sine==0&&scale==1;
        const Point lo=sub(box.query.lo,point(p.pos)),hi=sub(box.query.hi,point(p.pos));
        auto place=[&](const float *v){
            return Point{p.pos[0]+o.cosine*v[0]+o.sine*v[2],p.pos[1]+scale*v[1],
                         p.pos[2]-o.sine*v[0]+o.cosine*v[2]};
        };
        const auto *groups=same?local_faces.find(m,blockers[i].at,blockers[i].bytes):nullptr;
        const float least[]={lo.x,lo.y,lo.z},most[]={hi.x,hi.y,hi.z};
        auto overlap=[&](const face_groups::Bounds &b){return b.touches(least,most);};
        auto outside=[](float x,float y,float z,float a,float b){
            return (x<a&&y<a&&z<a)||(x>b&&y>b&&z>b);
        };
        for(unsigned k=0;k<m->passes;k++){
            const Surface &s=surfaces(m)[k];
            if(s.layer||(s.lod!=255&&s.lod)||s.first>m->indices||s.indices>m->indices-s.first)continue;
            if(face_groups::visit(s,groups,overlap,[&](unsigned j){
                if(idx[j]>=m->vertices||idx[j+1]>=m->vertices||idx[j+2]>=m->vertices)return false;
                const float *a=packed_at(m,idx[j])->p,*b=packed_at(m,idx[j+2])->p,*c=packed_at(m,idx[j+1])->p;
                if(same&&(outside(a[0],b[0],c[0],lo.x,hi.x)||outside(a[2],b[2],c[2],lo.z,hi.z)))return false;
                if(outside(a[1]*scale,b[1]*scale,c[1]*scale,lo.y,hi.y))return false;
                n+=box.project(place(a),place(b),place(c),triangles+n,max_triangles-n);
                return n==max_triangles;
            }))return n;
        }
    }
    return n;
}
