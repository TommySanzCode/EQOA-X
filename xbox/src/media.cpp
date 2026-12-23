// Read the generated asset streams into bounded native Xbox caches.
#include "media.h"
#include "disk.hpp"
#include "world_ids.hpp"
#include "mesh_stream.hpp"
#include "flora.hpp"
#include <cstdio>
#include <cstring>

namespace {
client::File geometry[MEDIA_FILES],texture[MEDIA_FILES],animations;
constexpr unsigned size=4*1024*1024;
unsigned char *bytes;
unsigned top;
mesh_stream::Window window;
bool title_in_cache;
client::File ground;
flora::Grid grass;
bool planted;
struct Entry { unsigned kind,key,start,limit,turn; };
Entry cache[4096];
// The high bit says a key from this bucket may live in a second
// group of four. The low bits rotate victims only when both are full.
unsigned char next_mesh[1024];
unsigned turn=1;
ActorInfo models[1024];
unsigned model_count;
constexpr unsigned sample_capacity=5376*1024;
unsigned char *samples;
unsigned sample_size;

bool pair(unsigned kind,const char *stem){
    char path[56];
    snprintf(path,sizeof path,"data\\%s.geo",stem);
    if(!geometry[kind].open(path))return false;
    snprintf(path,sizeof path,"data\\%s.tex",stem);
    return texture[kind].open(path);
}
}
bool open_zone_assets(unsigned world){
    window.reset();
    char stem[12];snprintf(stem,sizeof stem,"w%u",world);
    for(auto &e:cache)if(e.kind==MEDIA_WORLD||e.kind==MEDIA_FLORA)e.turn=0;
    video_flush_textures(MEDIA_WORLD);
    video_flush_textures(MEDIA_FLORA);
    planted=false;
    ground.close();geometry[MEDIA_FLORA].close();texture[MEDIA_FLORA].close();
    if(!pair(MEDIA_WORLD,stem))return false;
    if(area_id::playable(world)){
        char path[32];snprintf(path,sizeof path,"data\\g%u.flr",world);
        snprintf(stem,sizeof stem,"g%u",world);
        planted=ground.open(path)&&grass.load(ground)&&pair(MEDIA_FLORA,stem);
    }
    return true;
}
extern "C" void media_flora(const float *eye,const float *combined){
    if(!planted||!(eye[0]>=-40&&eye[2]>=-40&&eye[0]<28100&&eye[2]<34100))return;
    // VI truncates negative offsets towards zero then subtracts one, even
    // on an exact negative multiple of 40 inside the 2000-unit cell.
    const auto sub=[](float v){
        int cell=int(v/2000);
        float offset=v-cell*2000.f-1000.f;
        int n=int(offset/40.f)-(offset<0);
        return cell*50+25+(n< -25?-25:n>24?24:n);
    };
    const int x=sub(eye[0]),z=sub(eye[2]);
    if(!grass.update(ground,x,z))return;
    grass.gather(x,z,eye,frustum::camera(combined,true));
    Place origin{};origin.scale=1;memset(origin.color,255,4);
    Draw d{};d.kind=MEDIA_FLORA;d.place=&origin;
    float matrix[16];d.mount=matrix;
    // Many interleaved plants use the same few models. Cache pointers only
    // for this traversal and only while the geometry ring is unchanged.
    // A failed read can also advance the allocation cursor.
    const Mesh *recent[sizeof grass.models/sizeof grass.models[0]]={};
    unsigned cursor=top,lap=turn;
    for(unsigned i=0;i<grass.used;i++){
        const auto &v=grass.visible[i];
        const unsigned alpha=flora::opacity(v.distance2);
        if(!alpha)continue;
        const unsigned id=v.p->model;
        if(cursor!=top||lap!=turn||title_in_cache){
            memset(recent,0,sizeof recent);cursor=top;lap=turn;
        }
        d.mesh=recent[id];
        if(!d.mesh){
            const auto &model=grass.models[id];
            d.mesh=media_mesh(MEDIA_FLORA,model.at,model.bytes);
            if(cursor!=top||lap!=turn){
                memset(recent,0,sizeof recent);cursor=top;lap=turn;
            }
            if(!d.mesh)continue;
            recent[id]=d.mesh;
        }
        v.p->matrix(matrix);
        d.tint=0x00ffffff|(alpha<<24);
        draw_model(&d);
    }
#ifdef XBOX
    video_ground_done();
#endif
}


extern "C" int media_text(const char *name,char *dest,unsigned capacity){
    client::File f{};
    if(!capacity||!f.open(name))return 0;
    bool ok=f.bytes<capacity&&f.read(0,dest,f.bytes);
    if(ok)dest[f.bytes]=0;
    f.close();return ok;
}
extern "C" int reserve_region();
extern "C" int reserve_media(){
    if(!bytes)bytes=static_cast<unsigned char*>(VirtualAlloc(nullptr,size+sample_capacity,
                                            MEM_COMMIT|MEM_RESERVE,PAGE_READWRITE));
    if(!bytes)return 0;
    samples=bytes+size;
    return reserve_region();
}
extern "C" int media_init(){
    client::File idx{},frame{};
    unsigned h[4];
    if(!idx.open("data\\actors.idx")||!idx.read(0,h,sizeof h)||memcmp(h,"XA06",4)||h[1]>1024||
       !idx.read(16,models,h[1]*sizeof(ActorInfo))) {idx.close();return 0;}
    idx.close();model_count=h[1];
    for(unsigned i=0;i<model_count;i++)if(models[i].levels>16||models[i].cutoffs>16)return 0;
    if(!frame.open("data\\actors.frm") || frame.bytes>sample_capacity ||
       !frame.read(0,samples,frame.bytes)){frame.close();return 0;}
    sample_size=frame.bytes;frame.close();
    return animations.open("data\\actors.ani")&&pair(MEDIA_ACTOR,"actors")&&pair(MEDIA_SKY,"sky");
}
extern "C" const ActorInfo *media_actor(unsigned key){
    unsigned l=0,r=model_count;
    while(l<r){
        unsigned m=(l+r)/2;
        if(models[m].id<key)l=m+1;else r=m;
    }
    return l<model_count&&models[l].id==key?&models[l]:nullptr;
}
extern "C" int media_meta(const ActorInfo *m,void *dest,unsigned cap){
    return m&&m->anim_size&&m->anim_size<=cap&&animations.read(m->anim,dest,m->anim_size);
}
extern "C" const void *media_clip(unsigned at,unsigned n){
    return at<=sample_size&&n<=sample_size-at?samples+at:nullptr;
}

// UI and world meshes are mutually exclusive. Let the server screen borrow
// cache RAM until the first 3D asset requests it. No extra world heap needed.
extern "C" void *media_title_scratch(unsigned required,int *fresh){
    if(!bytes || required>size)return nullptr;
    *fresh=!title_in_cache;
    if(!title_in_cache){
        window.reset();
        memset(cache,0,sizeof cache);
        memset(next_mesh,0,sizeof next_mesh);
        top=0;
        title_in_cache=true;
    }
    return bytes;
}
// Addresses remain borrowed only until the next cache lookup. Each entry records
// its generation so wrapping over part of a previous mesh invalidates it too.
static const Mesh *lookup(unsigned kind,unsigned at,unsigned n,bool fetch){
    // Some actors consist entirely of attached particles. A header alone
    // cannot contain even one vertex. Leave the mesh ring untouched so
    // the same empty body does not cause another file read every frame.
    if(kind>=MEDIA_FILES||n<sizeof(Mesh)||n>size||
       (kind==MEDIA_ACTOR&&n==sizeof(Mesh)))return nullptr;
    if(!fetch&&title_in_cache)return nullptr;
    title_in_cache=false;
    const unsigned hash=(at>>2)*2654435761u;
    const unsigned bucket=(hash>>22)^((kind*523u)&1023);
    Entry *base=cache+bucket*4,*slot=nullptr;
    // A busy view can fit in the ring but collide in one directory set.
    // Avoid repeated HDD seeks for those meshes without allocating more
    // RAM. Probe the alternate set on insertion or after a previous spill.
    unsigned char &hint=next_mesh[bucket];
    for(unsigned probe=0;probe<2;++probe){
        Entry *group=probe?cache+((bucket^((hash>>12)|1u))&1023u)*4:base;
        for(unsigned i=0;i<4;i++){
            auto &e=group[i];
            if(!e.turn||(e.turn!=turn&&(e.turn+1!=turn||e.start<top))){
                if(!slot)slot=&e;
                continue;
            }
            if(e.key==at&&e.kind==kind&&e.limit-e.start==n)
                return reinterpret_cast<const Mesh*>(bytes+e.start);
        }
        if(!(hint&128)&&(!fetch||slot))break;
    }
    if(!fetch)return nullptr;
    if(!slot){
        slot=base+(hint&3);
        hint=(hint&128)|((hint+1)&3);
    }else if(slot<base||slot>=base+4)hint|=128;
    if(top+n>size){top=0;turn++;}
    const unsigned start=top;
    top=(top+n+15u)&~15u;
    if(!(kind==MEDIA_WORLD&&window.take(at,bytes+start,n,mesh_stream::nearby))&&
       !geometry[kind].read(at,bytes+start,n))return nullptr;
    auto *m=reinterpret_cast<Mesh*>(bytes+start);
    if(!m->vertices||m->vertices>65535||m->indices>n/2||m->passes>n/72||m->skinned>1||
       16u+m->vertices*mesh_stride(m)+m->indices*2+m->passes*72>n)return nullptr;
    // The disc compiler now folds complete, byte-identical vertices.
    // Older streams with repeats still draw in the same triangle order.
    *slot={kind,at,start,start+n,turn};
    return m;
}
extern "C" const Mesh *media_mesh(unsigned kind,unsigned at,unsigned n){
    return lookup(kind,at,n,true);
}
// A failed combined read leaves the ordinary per-model path available.
extern "C" void media_prepare_world(unsigned offset,unsigned size){
    window.fill(offset,size,[](unsigned at,void *dest,unsigned n){
        return geometry[MEDIA_WORLD].read(at,dest,n);
    });
}
extern "C" const Mesh *media_cached_world(unsigned at,unsigned n){
    return lookup(MEDIA_WORLD,at,n,false);
}
// Read a variant's small palette into cached memory. Stream its indices
// directly into the resident page, including the 256-square giant actors.
extern "C" int media_actor_p8(const Surface *s,void *palette,void *target,unsigned capacity){
    if(s->bytes<1024||s->bytes>capacity||s->bytes-1024<unsigned(s->width)*s->height)return 0;
    return texture[MEDIA_ACTOR].read(s->offset,palette,1024)&&
           texture[MEDIA_ACTOR].read(s->offset+1024,(unsigned char*)target+1024,s->bytes-1024);
}
extern "C" int media_texture(unsigned kind,const Surface *s,void *target,unsigned capacity){
    // NV2A P8 accepts the converted palette and mip chain directly. Leave
    // both in GPU-addressable memory with one aligned palette per texture.
    if(kind>=MEDIA_FILES || s->bytes<1024 || s->bytes>capacity ||
       s->bytes-1024<unsigned(s->width)*s->height)return 0;
    return texture[kind].read(s->offset,target,s->bytes);
}
