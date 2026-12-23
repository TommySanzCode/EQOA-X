// Animation metadata is local to each active actor. Immutable keyframes are
// shared. Original locomotion and action dispatch both use VICSprite slots.
#include "actors.h"
#include "media.h"
#include "sky.h"
#include "shadow.hpp"
#include "actor_bounds.hpp"
#include "frustum.hpp"
#include "eqoa_skin.h"
#include "shared_pose.hpp"
#ifdef PROFILE_RENDER
extern "C" { volatile unsigned pose_summary[5]; }
#endif
#include "sound.h"
#include "wardrobe.hpp"
#include "weapons.hpp"
#include "effects.h"
#include "worn.hpp"
#include <cmath>
#include <cstring>
namespace {
constexpr unsigned N=48;
float camera[3];
// Test a sphere around the model origin. This avoids skinning every vertex
// behind the camera while still advancing animation, audio, spells and trails.
const frustum::View *field_view;
bool on_screen(const Creature &c,const ActorInfo &info,float scale){
    if(!field_view||c.local)return true;
    const float off=(info.levels&&info.levels<=16)?info.distances[info.levels-1]:500.f;
    const shadow::Point d=shadow::sub(shadow::point(c.pos),shadow::point(camera));
    if(off>0&&shadow::dot(d,d)>=off*off)return false;
    float r2=0;
    for(unsigned k=0;k<3;k++){
        float w=fmaxf(fabsf(info.low[k]),fabsf(info.high[k]));
        r2+=w*w;
    }
    // A bind pose omits reach during a swing and attached gear.
    const float radius=1.5f*sqrtf(r2)*fabsf(scale)+2.0f;
    if(lighting.clip_z>0&&field_view->beyond(c.pos,radius,lighting.clip_z))return false;
    return field_view->sphere(c.pos,radius);
}
float distance_squared(const float *at){
    float x=at[0]-camera[0],y=at[1]-camera[1],z=at[2]-camera[2];
    return x*x+y*y+z*z;
}
unsigned level(const ActorInfo &info,const float *at){
    unsigned k=0;float d=distance_squared(at);
    while(k+1<info.levels&&d>info.distances[k]*info.distances[k])++k;
    return k;
}
struct DiskHeader {unsigned bones,triggers,clips,items; int item_nodes[6];int slots[19][2],fx_nodes[10];unsigned sound;float gain;uint8_t emit[6][32];};
struct DiskBone {int parent,lod;EqoaPose bind;float fix[3];};
struct DiskClip {int id,frames;float rate;unsigned events,tracks,packed,at,bytes;};
static_assert(sizeof(EqoaPlayEntry)==52&&sizeof(DiskBone)==52&&sizeof(DiskHeader)==432);
struct Reader {
    unsigned char *p;unsigned left;
    template<class T> T *take(unsigned count=1){
        if(count>left/sizeof(T))return nullptr;
        auto v=reinterpret_cast<T*>(p);p+=sizeof(T)*count;left-=sizeof(T)*count;return v;
    }
};
skinning::Frame shared_poses;
struct Player {
    const ActorInfo *model;
    uint32_t id,last,action,pose_slot;
    float world[16],orientation[4];
    bool animated,pose_pending,basis_ready;
    DiskHeader *head;
    EqoaSprite sprite;
    EqoaTrigger triggers[EQOA_TRIGGERS];
    EqoaSkinNode skeleton[EQOA_BONES];
    EqoaPlayer player;
    EqoaTrack tracks[2100];
    EqoaClip clips[132];
    alignas(16) unsigned char info[24576];

    bool load(unsigned now,const unsigned char *resident){
        basis_ready=false;
        if(!model->anim_size||model->anim_size>sizeof info)return false;
        if(resident){
            if(resident!=info)memcpy(info,resident,model->anim_size);
        }else if(!media_meta(model,info,sizeof info))return false;
        Reader src{info,model->anim_size};
        head=src.take<DiskHeader>();
        if(!head||head->bones>EQOA_BONES||head->triggers>EQOA_TRIGGERS||head->clips>132)return false;
        EqoaPlayEntry *entries=src.take<EqoaPlayEntry>(66);
        DiskBone *bones=src.take<DiskBone>(head->bones);
        auto *events=src.take<unsigned>(head->triggers);
        if(!entries||!bones||!events)return false;
        sprite={};sprite.type=5;sprite.skeleton_type=model->skeleton;
        sprite.trigger_count=head->triggers;sprite.triggers=triggers;
        for(unsigned i=0;i<head->triggers;i++)triggers[i]={events[i],0};
        unsigned nt=0;
        for(unsigned j=0;j<head->clips;j++){
            DiskClip *d=src.take<DiskClip>();
            if(!d||d->tracks>EQOA_BONES||d->tracks>2100-nt||d->frames<1||d->packed>1)return false;
            auto *markers=src.take<EqoaMarker>(d->events);
            auto *rows=src.take<uint32_t>(d->tracks*2);
            auto *base=static_cast<const unsigned char*>(media_clip(d->at,d->bytes));
            if(!markers||!rows||!base)return false;
            clips[j]={d->id,d->frames,d->rate,(int)d->events,markers,(int)d->tracks,(int)d->packed,tracks+nt};
            for(unsigned a=0;a<d->tracks;a++){
                unsigned off=rows[a*2+1];
                if(off>d->bytes||(unsigned)d->frames>(d->bytes-off)/(d->packed?16:32))return false;
                tracks[nt++]={(int32_t)rows[a*2],base+off};
            }
        }
        if(eqoa_player_init(&player,&sprite,entries,clips,head->clips,head->bones,now,id&0x7fff))return false;
        for(unsigned i=0;i<head->bones;i++){
            auto &node=skeleton[i];node.parent=bones[i].parent;node.bind=bones[i].bind;
            memcpy(node.fix,bones[i].fix,sizeof node.fix);
            player.bones[i].cutoff=bones[i].lod;
        }
        if(eqoa_skin_bind(skeleton,player.bones,head->bones))return false;
        for(unsigned i=0;i<head->bones;i++)player.bones[i].local=player.bones[i].bind_local;
        return true;
    }
    bool update(const Creature &c,unsigned now,bool defer=false){
        pose_pending=false;
        shared_poses.remove(skeleton);
        // A stationary merchant or a guard walking straight keeps the
        // same basis. Compare all input bits, including signed zeros.
        const float z=c.scale>0?c.scale:model->scale;
        const float input[]={z,c.heading,c.pitch,c.roll};
        if(!basis_ready||memcmp(input,orientation,sizeof input)){
            const float co=cosf(c.heading)*z,si=sinf(c.heading)*z;
            const float a=sinf(c.pitch),b=cosf(c.pitch);
            const float axes[]={co,0,-si,0,a*si,b*z,a*co,0,b*si,-a*z,b*co,0};
            memcpy(world,axes,sizeof axes);world[15]=1;
            if(c.roll){
                const float cr=cosf(c.roll),sr=sinf(c.roll);
                for(int k=0;k<3;k++){
                    world[k]=cr*axes[k]+sr*axes[k+4];
                    world[k+4]=cr*axes[k+4]-sr*axes[k];
                }
            }
            memcpy(orientation,input,sizeof input);basis_ready=true;
        }
        memcpy(world+12,c.pos,12);
        for(int k=0;k<2;k++)sprite.slots[k].attack_type=c.attack_type[k];
        player.now=now;
        player.random_sample=((now*1103515245u+id)>>16)&0x7fff;
        EqoaScene scene{nullptr,eqoa_set_animation,&player.context};
        bool first_death=c.gait==14&&!sprite.dead;
        sprite.dead=c.gait==14;
        if(c.gait<EQOA_PLAYLIST_SIZE&&(!sprite.dead||first_death))eqoa_set_locomotion(&sprite,c.gait,&scene);
        if(sprite.dead)action=c.action_number;
        if(!sprite.dead&&c.action_number!=action&&c.action<EQOA_PLAYLIST_SIZE){
            eqoa_set_action(&sprite,c.action,&scene);action=c.action_number;
        }
        float d=distance_squared(c.pos);
        unsigned cutoff=0;
        while(cutoff<model->cutoffs&&d>=model->bones[cutoff]*model->bones[cutoff])cutoff++;
        if(shared_poses.samples.process(model,model->id,player,(int)cutoff-1))return false;
        if(wisp_entries(c.style)){
            // The entries live in this player's private animation copy.
            // Suppress only the two movement sounds in slots 1 through 13.
            auto *entries=reinterpret_cast<EqoaPlayEntry *>(head+1);
            int saved[13][2];
            for(int j=0;j<13;j++)for(int k=0;k<2;k++){
                saved[j][k]=entries[j+1].sound[k];entries[j+1].sound[k]=-1;
            }
            sound_actor(&player,c.pos,c.instance,head->sound,head->gain);
            for(int j=0;j<13;j++)for(int k=0;k<2;k++)entries[j+1].sound[k]=saved[j][k];
        }else sound_actor(&player,c.pos,c.instance,head->sound,head->gain);
        // Always advance play slots, cutoffs, events and audio above.
        // Local transforms stay valid until this player is updated again.
        pose_slot=0;
        pose_pending=true;
        return defer||resolve_pose();
    }
    bool resolve_pose(){
        if(!pose_pending)return true;
        if(!shared_poses.update(model,skeleton,player.bones,head->bones))return false;
        pose_pending=false;
        pose_slot=shared_poses.slot;
        return true;
    }
};
Player pool[N];
shadow::Footprint footprints[shadow::max_queue];
unsigned caster_count;
void queue_shadow(const Player &p){
    if(!field_view||caster_count==shadow::max_queue||
       !shadow::within(shadow::point(p.world+12),shadow::point(camera)))return;
    shadow::Point nodes[6];
    for(unsigned i=0;i<6;i++){
        unsigned j=(unsigned)p.head->fx_nodes[shadow::slots[i]];
        nodes[i]=shadow::point(p.world+12);
        if(j>=p.head->bones)continue;
        const float *q=p.skeleton[j].model.m[3];
        float xyz[3];
        for(unsigned k=0;k<3;k++)
            xyz[k]=q[0]*p.world[k]+q[1]*p.world[k+4]+q[2]*p.world[k+8]+p.world[k+12];
        nodes[i]=shadow::point(xyz);
    }
    if(footprints[caster_count].init(p.world,nodes))++caster_count;
}
unsigned clock_ms,frame;
#include "trails.inc"
#include "worn.inc"
Player *actor(const Creature &c,const ActorInfo *m){
    Player *old=nullptr;
    for(auto &p:pool){
        if(p.model==m&&p.id==c.instance){p.last=frame;return &p;}
        if(p.last!=frame&&(!old||!p.model||p.last<old->last))old=&p;
    }
    if(!old)return nullptr;
    const unsigned char *resident=nullptr;
    // Only the immutable file contents are shared. Every instance reparses
    // its own buffer so no clip, marker or pose points into a reused slot.
    for(const auto &other:pool)if(other.model==m&&other.animated){
        resident=other.info;
        break;
    }
    old->id=c.instance;old->last=frame;old->action=0;old->model=m;
    old->animated=old->load(clock_ms,resident);
    return old;
}
unsigned color_argb(const uint8_t *c){
    return ((unsigned)c[3]<<24)|((unsigned)c[0]<<16)|((unsigned)c[1]<<8)|c[2];
}
unsigned shell(const PieceAura &a){
    switch(a.kind){
    case 0:case 2:case 4:case 6:return a.color[3]?color_argb(a.color):0;
    default:return 0;
    }
}
void illuminate(CostumeLayer &layer,const PieceAura &a){
    layer.shell=shell(a);
    if((a.kind==5||a.kind==6)&&a.color[3])layer.edge=color_argb(a.color);
}
void replace(CostumeLayer &layer,unsigned key,const uint8_t *color=nullptr){
    if(key){
        // Hair, blank layers and uniforms reuse this immutable table even
        // within one draw. Never retain a pointer to streamed texture data.
        static const wardrobe::Fabric *recent[32];
        auto &cached=recent[(key*2654435761u)>>27];
        if(!cached||cached->id!=key){
            unsigned l=0,n=sizeof wardrobe::fabrics/sizeof *wardrobe::fabrics,r=n;
            while(l<r){unsigned m=(l+r)/2;if(wardrobe::fabrics[m].id<key)l=m+1;else r=m;}
            if(l==n||wardrobe::fabrics[l].id!=key)return;
            cached=&wardrobe::fabrics[l];
        }
        const auto &f=*cached;
        layer.texture=key;layer.offset=f.at;layer.bytes=f.size;layer.width=f.w;layer.height=f.h;
        layer.mips=f.levels;layer.alpha=f.alpha;
    }
    if(color){layer.dye=1;memcpy(layer.color,color,4);}
}
void dress(CostumeLayer *layers,const Player &p,const ActorInfo &info,const Costume &look,bool helmet,const Appearance *extra){
    for(int i=0;i<19;i++){
        auto &l=layers[i];l.entry=p.head->slots[i][0];l.layer=p.head->slots[i][1];
    }
    for(unsigned i=0;i<5;i++){
        unsigned r=look.robe<4?look.robe:0;
        unsigned robe=(look.robe&0x80)?0:(i==0?wardrobe::robe[r][0]:i==3?wardrobe::robe[r][1]:0);
        if(robe)replace(layers[i],robe,look.robe_color);
        else {
            unsigned set=look.armor[i]<10?look.armor[i]:0;
            auto tex=wardrobe::armor[set][i];
            if(!set||tex)replace(layers[i],tex,look.dyes[i]);
        }
        if(extra){
            layers[i].covered=robe||look.armor[i];
            memcpy(layers[i].trim,extra->trims[i],4);illuminate(layers[i],extra->aura[robe?6:i]);
        }
    }
    bool hair=true;
    for(int j=11;j<16;j++)if(layers[j].entry<0)hair=false;
    if(hair){
        const auto tex=wardrobe::hair[look.hair[0]<8?look.hair[0]:7];
        auto show=[&](int i,bool v){replace(layers[i],v&&tex?tex:wardrobe::blank);};
        int length=look.hair[1],style=look.hair[2];
        for(int j=0;j<3;j++){
            show(8+j,j<style);
            show(16+j,j<style&&!helmet);
            show(11+j,j<length&&!helmet);
        }
        show(14,length>=2&&style>=2&&!helmet);show(15,true);
    }
    if((unsigned)info.race<11&&look.face<4)replace(layers[7],wardrobe::face[info.race][info.sex!=0][look.face]);
}
#include "cape_fit.inc"
void draw(const ActorInfo *info,Player *p,const Place &place,const float *mount,unsigned tint,const CostumeLayer *outfit=nullptr,float pitch=0,unsigned body=0,const uint32_t *paint=nullptr,unsigned rule=0,const BodyStyle *style=nullptr,unsigned emissive=0,const float *owner=nullptr){
    const Mesh *m=media_mesh(MEDIA_ACTOR,info->offset,info->bytes);
    if(!m)return;
    float size=0;for(int i=0;i<3;i++)size=fmaxf(size,info->high[i]-info->low[i]);
    Draw d{MEDIA_ACTOR,m,&place,p?p->skeleton:nullptr,p?(int)p->head->bones:0,mount,tint,outfit,level(*info,place.pos),pitch,body,.02f*size,info->offset,p?p->pose_slot:0,nullptr,nullptr,0,paint,0,style,emissive,owner,info->bytes};
    if(p&&!mount&&place.scale>0)d.basis=p->world;
    if(paint&&rule)d.pet_rule=pet_clothing_rule(m);
    pose_bounds::Box box{};
    if(field_view){
        if(pose_bounds::bounds(box,info,d,d.basis)){
            if(!field_view->box(box.lo,box.hi,.03f))return;
            if(media_occluded(box.lo,box.hi))return;
            if(d.pose&&m->skinned){d.low=box.lo;d.high=box.hi;}
        }
    }
    draw_model(&d);
}
}
extern "C" int actor_texture_swap(Surface *s,uint32_t id){
    CostumeLayer layer{};replace(layer,id);
    if(!layer.bytes)return 0;
    s->texture=id;s->offset=layer.offset;s->bytes=layer.bytes;s->width=layer.width;s->height=layer.height;
    s->mips=layer.mips;s->alpha=layer.alpha;return 1;
}
extern "C" const FabricTrim *actor_fabric(unsigned id){
    constexpr auto &table=wardrobe::trim_table;
    unsigned l=0,n=sizeof table/sizeof table[0],r=n;
    while(l<r){unsigned m=(l+r)/2;if(table[m].id<id)l=m+1;else r=m;}
    return l<n&&table[l].id==id?&table[l]:nullptr;
}
extern "C" void actors_clear(){shared_poses.reset();for(auto &p:pool){p.model=nullptr;p.last=0;}frame=0;memset(sweep::strips,0,sizeof sweep::strips);}
extern "C" void actors_trails(){sweep::render();}
extern "C" void actors_begin(uint32_t now,const float *eye,const float *combined){
    shared_poses.reset();
    caster_count=0;
    clock_ms=now;frame++;memcpy(camera,eye,sizeof camera);
    field_view=combined?&frustum::camera(combined,true):nullptr;
}
extern "C" void actors_shadows(){
#ifdef PROFILE_RENDER
    pose_summary[1]=shared_poses.requests;pose_summary[2]=shared_poses.hits;
    pose_summary[3]=shared_poses.bones;pose_summary[4]=shared_poses.reused;
    pose_summary[0]=0x314f5058;
#endif
    const Surface *s=sky_shadow();
    if(!s||!caster_count)return;
    static ShadowTriangle list[shadow::max_triangles*2];
    unsigned n=0;
    for(unsigned i=0;i<caster_count;i++){
        n+=shadow::receive(footprints[i],list+n);
        if(n>shadow::max_triangles){draw_shadows(s,list,n);n=0;}
    }
    if(n)draw_shadows(s,list,n);
}
extern "C" void actors_flock(const Creature *c,const float *tilt){
    const auto *m=media_actor(c->model);
    if(!m)return;
    Player *p=m->anim_size?actor(*c,m):nullptr;
    if(p&&(!p->animated||!p->update(*c,clock_ms)))p=nullptr;
    Place base{};memcpy(base.pos,c->pos,12);memset(base.color,255,4);
    base.scale=c->scale;base.yaw=c->heading;
    draw(m,p,base,tilt,0xffffffff);
}
static bool has_attachment(unsigned model){
    const unsigned i=attire::first(model);
    return i<attire::total&&worn::bindings[i].model==model;
}
// Check after advancing playback so a newly started swing is included.
// Ordinary held items do not need joint matrices until the owner is
// visible. Labels, targeting and spells can still resolve a pose on demand.
static bool can_defer_pose(const Player &p,const Creature &c){
    if(c.local)return false;
    const int hand=sweep::active_hand(p);
    if(hand>=0&&c.equipped[hand])return false;
    // Both clothing and item particles stop beyond the attachment range.
    // A dye or trim alone does not need an offscreen joint hierarchy.
    if(distance_squared(c.pos)>10000)return true;
    if(c.details){
        const auto &a=c.details->aura;
        for(int i=0;i<=7;i++)if(a[i].kind==3||a[i].kind==4)return false;
        for(int i=9;i<=12;i++)if(a[i].kind==3||a[i].kind==7||a[i].kind==9)return false;
    }
    if(has_attachment(c.model))return false;
    for(unsigned id:c.equipped)if(id&&has_attachment(id))return false;
    return true;
}
extern "C" void actors_submit(const Creature *who){
    auto &c=*who;
    auto *m=media_actor(c.model);
    if(!m)return;
    Player *p=m->anim_size?actor(c,m):nullptr;
    Place base{};
    memcpy(base.pos,c.pos,12);memset(base.color,255,4);
    base.yaw=c.heading;base.scale=c.scale>0?c.scale:m->scale;
    const bool visible=on_screen(c,*m,base.scale);
    if(p&&(!p->animated||!p->update(c,clock_ms,!visible)))p=nullptr;
    if(!visible&&(!p||can_defer_pose(*p,c)||!p->resolve_pose()))return;
    unsigned set=c.look.armor[5];
    auto *helmet=c.look.active&&set>0&&set<10?media_actor(wardrobe::armor[set][5]):nullptr;
    if(visible){
        CostumeLayer changes[19];
        if(p&&!wisp_entries(c.style))queue_shadow(*p);
        if(c.look.active&&p){
            memset(changes,0,sizeof changes);
            dress(changes,*p,*m,c.look,helmet!=nullptr,c.details);
        }
        draw(m,p,base,nullptr,c.color,c.look.active&&p?changes:nullptr,c.pitch,c.details?shell(c.details->aura[7]):0,c.pet_paint,c.pet_rule,c.style,c.emissive);
    }
    if(!p||p->pose_pending)return;
    if(visible&&c.cape){
        if(const Mesh *mesh=cape_fit::fit(c.model,c.cape,p->skeleton,p->head->bones,c.cape_color)){
            Draw cape{};
            cape.kind=MEDIA_ACTOR;cape.mesh=mesh;cape.place=&base;cape.pose=p->skeleton;
            cape.bones=p->head->bones;cape.tint=0xffffffff;cape.pitch=c.pitch;
            cape.geometry_offset=0xff000000u+c.cape;cape.basis=p->world;
            draw_model(&cape);
        }
    }
    sweep::sample(*p,c);
    attire::particles(*p,c,helmet!=nullptr);
    const unsigned crown=p->head->fx_nodes[8],root=p->head->fx_nodes[7];
    const unsigned node=crown<p->head->bones?crown:root;
    if(visible&&node<p->head->bones&&wisp_entries(c.style)){
        if(const auto *orb=media_actor(0x8143dc70u)){
            // Match the reference's 0.26 head diameter and 55% drop
            // from the helm attachment toward the root of the head.
            const auto &axis=p->skeleton[node].model.m;
            const auto &head=p->skeleton[root<p->head->bones?root:node].model.m;
            float size=.001f,mount[16]={};
            for(int k=0;k<3;k++)size=fmaxf(size,orb->high[k]-orb->low[k]);
            for(int k=0;k<3;k++){
                mount[12+k]=.45f*axis[3][k]+.55f*head[3][k];
                for(int b=0;b<3;b++){
                    mount[b*4+k]=axis[b][k]*(.26f/size);
                    mount[12+k]-=.5f*(orb->high[b]+orb->low[b])*mount[b*4+k];
                }
            }
            mount[15]=1;
            BodyStyle glow{};
            for(unsigned j=0;j<c.style->count;j++){
                const auto &part=c.style->part[j];
                if(part.kind==2&&part.value&&part.entries==wisp_entries(c.style)){
                    glow.count=1;glow.part[0]=part;glow.part[0].entries=~0u;
                    glow.part[0].rects=0;break;
                }
            }
            draw(orb,nullptr,base,mount,0xffffffffu,nullptr,c.pitch,0,nullptr,0,&glow,0,p->world);
        }
    }
    if(visible&&helmet&&node<p->head->bones){
        CostumeLayer helm[19]{};helm[0].entry=-2;
        replace(helm[0],0,c.look.dyes[5]);
        if(c.details){memcpy(helm[0].trim,c.details->trims[5],4);illuminate(helm[0],c.details->aura[5]);}
        draw(helmet,nullptr,base,&p->skeleton[node].model.m[0][0],0xffffffffu,helm,c.pitch,0,nullptr,0,nullptr,0,p->world);
    }
    if(!p->head->items)return;
    for(unsigned i=0;i<6;i++){
        if(!c.equipped[i])continue;
        const auto *item=media_actor(c.equipped[i]);
        int bone=p->head->item_nodes[i];
        if(!item||bone<0||(unsigned)bone>=p->head->bones)continue;
        if(c.details||has_attachment(c.equipped[i]))attire::item(*p,c,i,(unsigned)bone);
        if(!visible)continue;
        unsigned color=c.look.active&&i<3?color_argb(c.look.weapons[i]):0xffffffffu;
        unsigned glow=0;
        if(c.details&&i<3){
            const auto &auras=c.details->aura;
            const unsigned hand=i?10:9;
            glow=shell(auras[hand]);
            if(!glow)glow=shell(auras[hand+2]);
        }
        draw(item,nullptr,base,&p->skeleton[bone].model.m[0][0],color,nullptr,c.pitch,glow,nullptr,0,nullptr,0,p->world);
    }
}

static Player *current(unsigned id){
    for(auto &p:pool)if(p.model&&p.id==id&&p.last==frame&&p.animated)return &p;
    return nullptr;
}
extern "C" void actors_pose(const Creature *c){
    const ActorInfo *m=media_actor(c->model);
    if(!m||!m->anim_size)return;
    // A hidden or first-person body needs playback and audio. Resolve its
    // matrices only if actor_slot actually requests a joint this frame.
    Player *p=actor(*c,m);if(p&&p->animated)p->update(*c,clock_ms,true);
}
extern "C" int actor_type5(unsigned actor,unsigned model){
    auto *p=current(actor);
    return p&&p->model->id==model&&p->sprite.type==5;
}
extern "C" int actor_slot(unsigned id,int slot,float *out){
    Player *p=current(id);if(!p)return 0;
    unsigned node=(unsigned)slot<10?unsigned(p->head->fx_nodes[slot]):~0u;
    if(node>=p->head->bones){memcpy(out,p->world,64);return 1;}
    // A hidden speaker, name label or spell can still request a joint.
    if(!p->resolve_pose())return 0;
    auto &m=p->skeleton[node].model.m;
    for(int i=0;i<4;i++)for(int j=0;j<4;j++)
        out[i*4+j]=m[i][0]*p->world[j]+m[i][1]*p->world[4+j]+m[i][2]*p->world[8+j]+m[i][3]*p->world[12+j];
    return 2;
}
extern "C" unsigned actor_cast(unsigned id,int command,int which,int trail,const float *rgb,int *markers){
    for(int k=0;k<4;k++)markers[k]=-1;
    Player *p=current(id);if(!p)return ~0u;
    EqoaSprite *s=&p->sprite;
    EqoaScene scene{&s,eqoa_set_animation,&p->player.context};
    if(command==15){
        EqoaActor owner{0};EqoaSpellDriver driver{&owner,~0u,{}};
        EqoaAttackEvent attack{which,trail,{}};
        memcpy(attack.rgb_bits,rgb,12);eqoa_play_attack(&driver,&attack,&scene);
        memcpy(markers,driver.trigger_indices,16);return driver.action;
    }
    if(unsigned(which)>=EQOA_PLAYLIST_SIZE)return ~0u;
    unsigned result=eqoa_set_action(s,which,&scene);
    static const char *const names[]={"Spell FX 1","Spell FX 2","Spell FX 3","Spell FX 4"};
    for(int i=0;i<4;i++)if(eqoa_find_trigger(s,eqoa_hash_resource_id(names[i]),markers+i))
        eqoa_reset_trigger(s,markers[i]);
    return result;
}
extern "C" int actor_wait(unsigned id,unsigned handle,int marker){
    Player *p=current(id);
    if(!p)return 1;
    if(marker==-2)return handle==~0u||eqoa_is_action_complete(&p->sprite,handle);
    return unsigned(marker)<p->head->triggers&&eqoa_has_tripped(&p->sprite,marker);
}
