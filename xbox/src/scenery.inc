#include "clip_sides.h"
// Keep rigid geometry in the exact 32-byte GPU layout. The packed light
// inputs follow the vertex block. Two eight-bit channels have a sum <=510
// and a product <=65025, so their integer inputs survive without rounding.
// No geometry or texture cache pointers survive across frames.
typedef struct {
    float normal[3],inv;
    uint16_t add[3],sun;
} FixedLight;
// At a fixed placement, raw normals and baked colour completely determine
// the global lighting. A hash collision only replaces a candidate. A hit
// still requires an exact match of both inputs. Point lights use position
// as well and are evaluated independently after the global pass.
enum { LIGHT_REFERENCE=65535 }; // greater than the largest product 255*255
static float daylight_add[511];
typedef struct {uint16_t id,one_based;} RawLightIndex;
static inline unsigned lighting_source(RawLightIndex *recent,const Mesh *m,unsigned id,
                                       const PackedVertex *raw,unsigned next){
    unsigned n,c;
    __builtin_memcpy(&n,raw->n,4);
    __builtin_memcpy(&c,raw->light,4);
    unsigned key=((n^(c*193u))*2654435761u)>>23;
    RawLightIndex *slot=recent+key;
    if(slot->one_based){
        const PackedVertex *other=packed_at(m,slot->id);
        if(!__builtin_memcmp(other->n,raw->n,4)&&!__builtin_memcmp(other->light,raw->light,4))
            return slot->one_based-1;
    }
    *slot=(RawLightIndex){id,next+1};
    return next;
}

typedef struct {
    Place origin;
    float lo[3],hi[3];
    unsigned count,geometry_offset;
    unsigned lit,scrolling,base_layers,boxes;
    float ambient[3],sun[3],direction[3];
    unsigned char data[];
} FixedObject;
typedef struct {
    const Place *owner;
    unsigned generation,start;
} FixedRecord;
static FixedRecord fixed_records[4096];
static unsigned fixed_cursor,fixed_generation=1;
static unsigned char *fixed_data;
static int fixed_checked;
static unsigned fixed_capacity;
// Queued indices can refer to the previous lap of the CPU cache.
// A new object can reach those indices long before the next wrap.
static unsigned fixed_pending=~0u;
static unsigned scenery_memory_kib(void){return fixed_data?fixed_capacity/1024:0;}
static void clear_scenery(void){
    video_world_done();
    memset(fixed_records,0,sizeof fixed_records);
    fixed_cursor=0;fixed_generation=1;
}
static int fixed_valid(FixedRecord r){
    return r.generation&&(r.generation==fixed_generation||
        (r.generation+1==fixed_generation&&r.start>=fixed_cursor));
}
// The converter emits the original triangle order. A single material
// can span a whole room, so also bound consecutive runs of 32 triangles.
// Each run retains the exact interval of referenced compact vertices.
// The 262144-index and 1024-pass limits below bound the scratch array.
enum { RUN_INDICES=96, MAX_RUNS=1024+262144/RUN_INDICES };
typedef struct {
    PassBox box;
    uint16_t first,end;
} DrawRun;
static inline unsigned run_count(unsigned indices){
    return (indices+RUN_INDICES-1)/RUN_INDICES;
}
static FixedObject *prepare_scenery(const Draw *d,const float matrix[16]){
    const Place *o=d->place;
    const Mesh *m=d->mesh;
    if(m->vertices>8192||m->skinned||!m->passes||m->indices>65535||
       d->mount||d->pose||d->outfit||d->body||d->pitch||d->lod)return NULL;
    if(!fixed_checked){
        fixed_checked=1;
        for(unsigned i=0;i<511;i++)daylight_add[i]=i*(1.f/255.f);
        unsigned free=free_kib();
        // Keep the same allocation limit for busy outdoor views.
        // Leave at least 6.5 MiB for everything
        // else, and keep both smaller configurations available.
        if(free>=12800){
            fixed_capacity=6144u*1024;
            fixed_data=VirtualAlloc(NULL,fixed_capacity,MEM_RESERVE|MEM_COMMIT,PAGE_READWRITE);
        }
        if(free>=12288&&!fixed_data){
            fixed_capacity=4608u*1024;
            fixed_data=VirtualAlloc(NULL,fixed_capacity,MEM_RESERVE|MEM_COMMIT,PAGE_READWRITE);
        }
        if(free>=10240&&!fixed_data){
            fixed_capacity=3072u*1024;
            fixed_data=VirtualAlloc(NULL,fixed_capacity,MEM_RESERVE|MEM_COMMIT,PAGE_READWRITE);
        }
    }
    if(!fixed_data)return NULL;
    unsigned bucket=((uint32_t)((uintptr_t)o>>3)*2654435761u)>>22;
    FixedRecord *base=fixed_records+bucket*4,*record=NULL;
    for(unsigned k=0;k<4;k++){
        FixedRecord *r=base+k;
        if(!fixed_valid(*r)){if(!record)record=r;continue;}
        if(r->owner!=o)continue;
        FixedObject *obj=(FixedObject*)(fixed_data+r->start);
        if(obj->geometry_offset==d->geometry_offset&&!memcmp(&obj->origin,o,sizeof *o)){
            PROFILE_ADD(CACHED,obj->count);
            return obj;
        }
        record=r;
    }
    if(!record)record=base+((o->offset>>5)&3);
    // The cached world coordinates already include this rotation.
    // Compute it only for a new record. Pitched and attached objects
    // have already selected the general path above.
    float placement[16];
    if(!matrix&&o->kind){
        float scale=o->scale>0?o->scale:1;
        float c=cosf(o->yaw)*scale,s=sinf(o->yaw)*scale;
        float local[16]={c,0,-s,0,0,scale,0,0,s,0,c,0,o->pos[0],o->pos[1],o->pos[2],1};
        memcpy(placement,local,sizeof local);matrix=placement;
    }
    const Surface *mats=surfaces(m);
    const uint16_t *ix=mesh_indices(m);
    // A base coat and an overlay may share indices and still have different
    // mappings. Number vertices separately each time the mapping changes.
    // The cached indices follow the pass order, including repeated triangles.
    static uint16_t compact[8192];
    if(m->passes>1024)return NULL;
    memset(compact,0,sizeof(uint16_t)*m->vertices);
    unsigned nv=0,ni=0,group=0,boxes=0;
    for(unsigned j=0;j<m->passes;j++){
        const Surface *s=mats+j;
        if(s->first>m->indices||s->indices>m->indices-s->first||s->indices%3||
           (s->lod!=255&&s->lod!=0))return NULL;
        if(!j||!same_mapping(s,s-1))group++;
        ni+=s->indices;
        if(ni>262144)return NULL;
        boxes+=run_count(s->indices);
        for(unsigned k=s->first;k<s->first+s->indices;k++){
            unsigned id=ix[k];
            if(id>=m->vertices)return NULL;
            if(compact[id]!=group){compact[id]=group;nv++;}
        }
    }
    if(!nv||nv>vertex_limit-stream_first(sizeof(LitVertex)))return NULL;
    if(nv<96||boxes<2)boxes=0;
    if(boxes>MAX_RUNS)return NULL;
    unsigned n=(sizeof(FixedObject)+nv*(sizeof(LitVertex)+sizeof(FixedLight))+m->passes*sizeof(unsigned)+
                boxes*sizeof(DrawRun)+ni*2+15u)&~15u;
    if(n>fixed_capacity)return NULL;
    if(fixed_cursor+n>fixed_capacity){
        video_world_done();
        fixed_cursor=0;
        if(!++fixed_generation)clear_scenery();
    }
    if(fixed_cursor+n>fixed_pending)video_world_done();
    *record=(FixedRecord){o,fixed_generation,fixed_cursor};
    FixedObject *obj=(FixedObject*)(fixed_data+fixed_cursor);
    fixed_cursor+=n;
    obj->origin=*o;obj->count=nv;obj->geometry_offset=d->geometry_offset;
    PROFILE_ADD(NEW,nv);
    obj->lit=0;obj->scrolling=0;obj->base_layers=0;
    LitVertex *stream=(LitVertex*)obj->data;
    FixedLight *inputs=(FixedLight*)(stream+nv);
    unsigned *limits=(unsigned*)(inputs+nv);
    obj->boxes=boxes;
    DrawRun *bounds=(DrawRun*)(limits+m->passes);
    uint16_t *indices=(uint16_t*)(bounds+boxes);
    unsigned char white_light[]={0,0,0,255};
    const unsigned char *instance=o->kind?o->color:white_light;
    static RawLightIndex recent[512];
    memset(recent,0,sizeof recent);
    unsigned next=0,start=0;
    memset(compact,0,sizeof(uint16_t)*m->vertices);
    for(unsigned j=0;j<m->passes;j++){
        const Surface *s=mats+j;
        int animated=s->scroll[0]!=0||s->scroll[1]!=0;
        if(animated)obj->scrolling=1;
        if(j<32&&near_texture_eligible(s))obj->base_layers|=1u<<j;
        if(!j||!same_mapping(s,s-1))start=next;
        const float *uv=s->uv;
        for(unsigned k=s->first;k<s->first+s->indices;k++){
            unsigned id=ix[k];
            // One-based index. Older groups are outside this group's range.
            if(compact[id]<=start){
                const PackedVertex *raw=packed_at(m,id);
                Vertex v;
                vertex_pose(&v,raw,d);
                if(o->kind)transform(&v,matrix);
                LitVertex *a=stream+next;
                FixedLight *light=inputs+next;
                const float *normal=v.normal;
                for(unsigned axis=0;axis<3;axis++){
                    float x=v.pos[axis];
                    if(!next||x<obj->lo[axis])obj->lo[axis]=x;
                    if(!next||x>obj->hi[axis])obj->hi[axis]=x;
                    a->pos[axis]=x;light->normal[axis]=normal[axis];
                    light->add[axis]=raw->light[axis]+instance[axis];
                }
                unsigned prior=lighting_source(recent,m,id,raw,next);
                if(prior<next){
                    // Reuse the existing storage. The original vertex stays
                    // in this block and is always shaded before its copies.
                    light->inv=inputs[prior].inv;
                    light->sun=LIGHT_REFERENCE;
                    light->add[0]=(uint16_t)prior;
                }else{
                    light->inv=1/shade_root(shade_floor(.000001f,normal[0]*normal[0]+normal[1]*normal[1]+normal[2]*normal[2]));
                    light->sun=raw->light[3]*instance[3];
                }
                // Animated layers add the offset to the translation row
                // before applying the transform in ConstructTextPass.
                a->uv[0]=raw->uv[0]*uv[0]+raw->uv[1]*uv[2];
                a->uv[1]=raw->uv[0]*uv[1]+raw->uv[1]*uv[3];
                if(!animated){a->uv[0]+=uv[4];a->uv[1]+=uv[5];}
                compact[id]=++next;
            }
            // Use the final referenced position. Consecutive materials
            // can share vertices with different index ranges.
            if(boxes){
                unsigned at=k-s->first,index=compact[id]-1;
                DrawRun *run=bounds+at/RUN_INDICES;
                const float *pos=stream[index].pos;
                if(at%RUN_INDICES==0){
                    run->first=(uint16_t)index;run->end=(uint16_t)(index+1);
                    __builtin_memcpy(run->box.low,pos,12);
                    __builtin_memcpy(run->box.high,pos,12);
                }else{
                    if(index<run->first)run->first=(uint16_t)index;
                    if(index>=run->end)run->end=(uint16_t)(index+1);
                    for(unsigned a=0;a<3;a++){
                        if(pos[a]<run->box.low[a])run->box.low[a]=pos[a];
                        if(pos[a]>run->box.high[a])run->box.high[a]=pos[a];
                    }
                }
            }
            *indices++=compact[id]-1;
        }
        if(boxes)bounds+=run_count(s->indices);
        limits[j]=next;
    }
    return obj;
}
static unsigned draw_segment(const uint16_t *ix,unsigned count,unsigned start,unsigned open,int more){
    // 240 indices in 120 dwords leave room for BEGIN, END and an odd
    // last index within pbkit's 128 dword limit. Both rebased indices are
    // in [0,65535]. Even when start represents a negative displacement,
    // adding start*65537 modulo 2^32 gives the exact packed pair.
    const uint32_t both=start*0x10001u;
    while(count){
        unsigned take=count>240?240:count;
        int end=(take==count&&!more)||open>=15360||field_last_block();
        uint32_t *p=field_begin(take/2+7);
        if(!open)p=pb_push1(p,NV097_SET_BEGIN_END,TRIANGLES);
        pb_push(p++,0x40000000|NV097_ARRAY_ELEMENT16,take/2);
        for(unsigned i=0;i<take/2;i++){
            uint32_t pair=ix[0]|((uint32_t)ix[1]<<16);
            *p++=pair+both;
            ix+=2;
        }
        if(take&1)p=pb_push1(p,NV097_ARRAY_ELEMENT32,start+*ix++);
        if(end)p=pb_push1(p,NV097_SET_BEGIN_END,NV097_SET_BEGIN_END_OP_END);
        field_end(p);
        open=end?0:open+take;
        count-=take;
    }
    return open;
}
static void draw_short_indices(const uint16_t *ix,unsigned count,unsigned start){
    draw_segment(ix,count,start,0,0);
}
#include "scenery_groups.inc"
static inline Vertex scenery_vertex(const LitVertex *v,const FixedLight *source,
                                    const SceneLight *const *nearby,unsigned num,const float *scroll){
    const float *n=source->normal;
    Vertex out;
    __builtin_memcpy(out.pos,v->pos,12);__builtin_memcpy(out.normal,v->light,12);
    for(int k=0;k<2;k++)out.texcoord[k]=v->uv[k]+scroll[k];
    out.normal[3]=1;
    for(unsigned k=0;k<num;k++){
        const SceneLight *a=nearby[k];
        float x=a->pos[0]-v->pos[0],y=a->pos[1]-v->pos[1],z=a->pos[2]-v->pos[2];
        float dot=x*n[0]+y*n[1]+z*n[2];
        if(dot<=0)continue;
        float dist=x*x+y*y+z*z;
        if(dist*a->inverse*a->inverse>=1||dist<=0)continue;
        float power=dot*source->inv*(1/shade_root(dist)-a->inverse);
        for(int i=0;i<3;i++)out.normal[i]+=a->color[i]*power;
    }
    return out;
}
static inline void scenery_scroll(const Surface *s,float *scroll){
    scroll[0]=scroll[1]=0;
    if(s->scroll[0]!=0||s->scroll[1]!=0){
        scroll_phase(s->scroll,ticks,scroll,scroll+1);
        scroll[0]+=s->uv[4];scroll[1]+=s->uv[5];
    }
}
// A room around the camera can stretch far behind it. Delay copying
// vertices and applying point lights until a surviving triangle first
// uses that vertex. Keep vertices behind the eye for edge intersections.
// Prepared indices only span passes with identical UV and scroll inputs.
static void clip_scenery(const Draw *d,const uint16_t *ix,unsigned nused,unsigned mask,unsigned steps,
                         uint8_t *codes,const LitVertex *stream,const FixedLight *inputs,
                         const SceneLight *const *nearby,unsigned num){
    unsigned built=0;
    memset(remap,0,nused*sizeof *remap);
    for(unsigned i=0;i<d->mesh->passes;i++){
        Surface selected;
        const Surface *s=near_texture_pass(surfaces(d->mesh)+i,i,mask,steps,&selected);
        if(skip_pass(d,i)){ix+=s->indices;continue;}
        unsigned n=0;
        int bound_material=0,single_batch=1;
        float scroll[2];
        scenery_scroll(surfaces(d->mesh)+i,scroll);
        for(unsigned j=0;j<s->indices;j+=3,ix+=3){
            unsigned t[3]={ix[0],ix[1],ix[2]};
            // Bits 0..5 represent side, near and far planes. Bit 6
            // marks a complete CPU vertex, independent of GPU ring wraps.
            if(codes[t[0]]&codes[t[1]]&codes[t[2]]&63)continue;
            for(unsigned q=0;q<3;q++){
                const unsigned v=t[q];
                if(codes[v]&64)continue;
                codes[v]|=64;
                ++built;
                model[v]=scenery_vertex(stream+v,inputs+v,nearby,num,scroll);
            }
            if(!bound_material){material(MEDIA_WORLD,s,d->place,d->tint,NULL);bound_material=1;}
            n=clip_triangle(t,n,nused,&single_batch);
        }
        submit(n);
    }
    scene_stats[16]+=built;
}

static int draw_scenery(const Draw *d,const float matrix[16]){
    PROFILE_BEGIN(t_cache);
    FixedObject *obj=prepare_scenery(d,matrix);
    PROFILE_END(CACHE_MS,t_cache);
    if(!obj){PROFILE_ADD(REJECTED,d->mesh->vertices);return 0;}
    float support[3];
    for(int k=0;k<3;k++)support[k]=m_view[k*4+2]>=0?obj->lo[k]:obj->hi[k];
    int clip=0;
    LitVertex *stream=(LitVertex*)obj->data;
    if(!(camera_depth(support)>=near_plane+.01f)){
        PROFILE_ADD(NEAR,obj->count);
        // A box may cross the plane even when the mesh is entirely in front.
        // Keep the unbounded fallback for larger meshes before any command.
        if(obj->count>POSE_CACHE)return 0;
        unsigned inside=0;
        for(unsigned j=0;j<obj->count;++j){
            depths[j]=camera_depth(stream[j].pos);
            inside+=depths[j]>=near_plane;
        }
        if(!inside)return 1;
        clip=inside!=obj->count;
    }
    const FixedLight *inputs=(const FixedLight*)(stream+obj->count);
    const unsigned *limits=(const unsigned*)(inputs+obj->count);
    const DrawRun *bounds=(const DrawRun*)(limits+d->mesh->passes);
    const uint16_t *ix=(const uint16_t*)(bounds+obj->boxes);
    static unsigned char keep[MAX_RUNS];
    unsigned first=0,end=obj->count;
    if(!clip&&schedule.enabled&&obj->boxes){
        first=obj->count;end=0;
        for(unsigned k=0;k<obj->boxes;k++){
            const DrawRun *run=bounds+k;
            keep[k]=!run_outside(&schedule.sides,&run->box,m_view,lighting.clip_z);
            if(!keep[k])continue;
            if(first>run->first)first=run->first;
            if(end<run->end)end=run->end;
        }
        if(first>=end)return 1;
        // Retain the unchanged full-page shortcut for small cuts.
        if(obj->count-end+first<64){first=0;end=obj->count;}
    }
    const SceneLight *nearby[8];
    unsigned num=0;
    for(int j=0;j<lighting.lights;j++){
        const SceneLight *light=lighting.point+j;
        float dist=0;
        for(int k=0;k<3;k++){
            float q=light->pos[k],dx=q<obj->lo[k]?obj->lo[k]-q:q>obj->hi[k]?q-obj->hi[k]:0;
            dist+=dx*dx;
        }
        if(dist*light->inverse*light->inverse<1)nearby[num++]=light;
    }
    if(!clip&&gpu_next+end-first>vertex_limit)wait_and_wrap();
    // All surviving indices are at least first. draw_segment carries
    // this unsigned displacement through both halves of a packed pair.
    unsigned start=gpu_next-first;
    PROFILE_BEGIN(t_light);
    if(num)PROFILE_ADD(LOCAL,obj->count);
    else PROFILE_ADD(STATIC,obj->count);
    if(!clip)scene_stats[16]+=end-first;
    // Only the global illumination is reusable. Fog and material colour
    // stay in the shader. Never bake a moving light into this block.
    if(!obj->lit||memcmp(obj->ambient,lighting.ambient,12)||
       memcmp(obj->sun,lighting.sun,12)||memcmp(obj->direction,lighting.light_dir,12)){
        memcpy(obj->ambient,lighting.ambient,12);
        memcpy(obj->sun,lighting.sun,12);
        memcpy(obj->direction,lighting.light_dir,12);
        for(unsigned j=0;j<obj->count;j++){
            const FixedLight *v=inputs+j;
            if(v->sun==LIGHT_REFERENCE){
                __builtin_memcpy(stream[j].light,stream[v->add[0]].light,12);
                continue;
            }
            const float *n=v->normal;
            float dot=n[0]*lighting.light_dir[0]+n[1]*lighting.light_dir[1]+n[2]*lighting.light_dir[2];
            float sun=shade_floor(0,dot*v->inv)*(v->sun*(1.f/65025.f));
            for(unsigned k=0;k<3;k++)
                stream[j].light[k]=lighting.ambient[k]+lighting.sun[k]*sun+daylight_add[v->add[k]];
        }
        obj->lit=placed_lit_version();
    }
    if(!clip){
        if(!num&&!obj->scrolling){
            if(!first&&end==obj->count)start=upload_fixed_vertices(stream,obj->count,obj->lit);
            else upload_scenery(stream+first,end-first); // Partial uploads have no page tag.
        }else{
            unsigned j=first;
            for(unsigned pass=0;pass<d->mesh->passes&&j<end;pass++){
                float scroll[2];
                scenery_scroll(surfaces(d->mesh)+pass,scroll);
                for(;j<limits[pass]&&j<end;j++){
                    Vertex out=scenery_vertex(stream+j,inputs+j,nearby,num,scroll);
                    emit(&out);
                }
            }
        }
    }
    // The queued path fences all vertex uploads once in video_world_done
    // before its first index. Clipped batches fence inside submit().
    if(!clip&&!schedule.enabled)__asm__ __volatile__("sfence" ::: "memory");
    PROFILE_END(LIGHT_MS,t_light);
    PROFILE_BEGIN(t_draw);
    unsigned steps=0;
    if(obj->base_layers&&schedule.enabled){
        for(unsigned k=0;k<3;k++)support[k]=m_view[4*k+2]>=0?obj->hi[k]:obj->lo[k];
        steps=near_texture_steps(camera_depth(support));
    }
    if(clip){
        static uint8_t codes[POSE_CACHE];
        for(unsigned j=0;j<obj->count;++j){
            unsigned sides=schedule.enabled?clip_sides(&schedule.sides,stream[j].pos):0;
            if(schedule.enabled&&lighting.clip_z>0&&depths[j]>lighting.clip_z+2.f)sides|=32;
            codes[j]=(uint8_t)(sides|(depths[j]<near_plane?16:0));
        }
        video_world_done();
        clip_scenery(d,ix,obj->count,obj->base_layers,steps,codes,stream,inputs,nearby,num);
    }
    else if(schedule.enabled){
        TileRange box=projected_range(schedule.projection,obj->lo,obj->hi);
        unsigned at=0;
        for(unsigned i=0;i<d->mesh->passes;i++){
            Surface selected;
            const Surface *s=near_texture_pass(surfaces(d->mesh)+i,i,obj->base_layers,steps,&selected);
            unsigned n=s->indices,runs=run_count(n);
            if(!n)continue;
            if(!skip_pass(d,i)){
                if(!obj->boxes){
                    queue_world(s,ix,start,d->tint,box);
                    scene_stats[13]+=n/3;
                }else{
                    // Coalesce consecutive runs. Neither the original
                    // winding nor the order of material layers changes.
                    for(unsigned r=0;r<runs;){
                        if(!keep[at+r]){++r;continue;}
                        const unsigned offset=r*RUN_INDICES;
                        do{++r;}while(r<runs&&keep[at+r]);
                        const unsigned count=(r<runs?r*RUN_INDICES:n)-offset;
                        if(count==n)queue_world(s,ix,start,d->tint,box);
                        else{
                            Surface span=*s;
                            span.indices=count;
                            queue_world(&span,ix+offset,start,d->tint,box);
                        }
                        scene_stats[13]+=count/3;
                    }
                }
            }
            ix+=n;
            at+=runs;
        }
    }else for(unsigned i=0;i<d->mesh->passes;i++){
        const Surface *s=surfaces(d->mesh)+i;
        if(skip_pass(d,i)){ix+=s->indices;continue;}
        if(!s->indices)continue;
        material(MEDIA_WORLD,s,d->place,d->tint,NULL);
        draw_short_indices(ix,s->indices,start);
        ix+=s->indices;
        scene_stats[12]++;scene_stats[13]+=s->indices/3;
    }
    PROFILE_END(DRAW_MS,t_draw);
    return 1;
}
