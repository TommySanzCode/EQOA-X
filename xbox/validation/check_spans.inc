// Exercise the same range selection, GPU index packing and transformed
// vertices as the field client against the entire converted actor file.
#define model work
#include "span.inc"
// Exercise draw_model's real fallback. No sky, costume, or shell belongs in
// this actor-only replay. Leave the scenery recorder's own assertions intact.
static unsigned drawing_mesh;
static void actor_material(unsigned kind,const Surface *s,const Place *o,unsigned tint,const CostumeLayer *paint){
    assert(kind==MEDIA_ACTOR&&s->indices&&o&&tint==0xffffffffu&&!paint);
}
#if __has_include("paint.inc")
#define actor_texture_swap(s,t) (abort(),0)
#include "paint.inc"
#undef actor_texture_swap
#define queue_plant(call) (abort(),0)
#define video_ground_done() ((void)0)
#define material_ink(k,s,o,t,p,i) (assert(!(i).first&&!(i).second&&!(i).cloth),actor_material(k,s,o,t,p))
#endif
#define material(...) actor_material(__VA_ARGS__)
#define vertex_stride(size) assert((size)==sizeof(LitVertex))
#define vertex_page() ((void)0)
#define glow_vertex(...) abort()
#define sky_more(...) (abort(),0)
#define sky_pass(...) (abort(),0)
#define inks 0
#define actor_fabric(...) (abort(),0)
#define brightest(...) (abort(),0)
#include "actor_draw.inc"
#undef brightest
#undef actor_fabric
#undef inks
#undef sky_pass
#undef sky_more
#undef glow_vertex
#undef vertex_page
#undef vertex_stride
#undef material
#undef material_ink
#undef video_ground_done
#undef queue_plant
#undef model
static void verify_fallback_draw(Draw d,unsigned expected){
    const Place placement={.kind=1,.scale=1};
    const float identity[]={1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1};
    d.place=&placement;d.tint=0xffffffffu;
    gpu_next=5;writes=triangle_writes=0;
    unsigned before=flushes;
    draw_model(&d);
    assert(before==flushes&&triangle_writes==expected);
    const Surface *s=surfaces(d.mesh);
    const uint16_t *ix=mesh_indices(d.mesh);
    unsigned at=0;
    for(unsigned i=0;i<d.mesh->passes;i++){
        const Surface *p=s+i;
        if(p->lod!=255&&p->lod!=d.lod)continue;
        for(unsigned j=p->first;j<p->first+p->indices;j++){
            assert(ix[j]<d.mesh->vertices&&at<writes&&data[at]>=5&&data[at]<gpu_next);
            const PackedVertex *source=packed_at(d.mesh,ix[j]);
            Vertex want;
            scalar_pose(&want,source,&d);want.normal[3]=1;
            scalar_transform(&want,identity);
            vertex_light(&want,source,&d);
            for(int k=0;k<2;k++)want.texcoord[k]=source->uv[0]*p->uv[k]+source->uv[1]*p->uv[k+2]+checked_translation(p,k);
            assert(!memcmp(&want,buffer+data[at],sizeof want));
            ++at;
        }
    }
    assert(at==writes);
    for(unsigned j=0;j<d.mesh->vertices;j++)assert(!slot[j]);
}
static void verify_actor_aliases(void){
    // An adjacent duplicate has its own UV, but all lighting and skin
    // inputs must match byte for byte before its position can be reused.
    typedef struct {PackedVertex raw;uint8_t bone[4],weight[4];} Weighted;
    _Static_assert(sizeof(Weighted)==36,"skinned stride");
    struct {Mesh m; Weighted points[260];} fixture={0};
    fixture.m=(Mesh){260,0,0,1};
    Draw d={.kind=MEDIA_ACTOR,.mesh=&fixture.m,.geometry_offset=0xfffffff0u};
    Weighted *v=fixture.points;
    for(unsigned i=0;i<260;i++){
        v[i].raw.p[2]=2;
        v[i].raw.n[0]=127;
        v[i].raw.light[3]=255;
        v[i].weight[0]=127;
        v[i].raw.uv[1]=i*.125f;
    }
    v[2].raw.n[1]=2;v[3].raw.light[0]=7;
    v[4].bone[0]=2;v[5].weight[0]=126;
    v[6].raw.p[2]=3;v[7]=v[6];v[7].raw.uv[0]=2;
    const uint8_t *a=actor_aliases(&d);
    assert(a&&a==actor_aliases(&d)&&!a[0]&&a[1]==1);
    for(unsigned i=2;i<=6;i++)assert(!a[i]);
    assert(a[7]==1);
    // Keep the same hash bucket occupied by an unrelated point. No
    // short code is permitted to wrap and reference stale output.
    d.geometry_offset--;
    v[0].raw.p[2]=8;
    for(unsigned i=1;i<259;i++)v[i].raw.p[2]=5;
    v[259]=v[0];
    a=actor_aliases(&d);assert(a&&!a[259]);
    d.kind=MEDIA_WORLD;assert(!actor_aliases(&d));
    d.kind=MEDIA_ACTOR;fixture.m.vertices=ALIAS_SIZE+1;assert(!actor_aliases(&d));
}
static void verify_actor_collisions(void){
    // Four IDs with a shared bucket must retain their independent
    // mappings. A fifth may displace one without aliasing the survivors.
    struct {Mesh m; PackedVertex v[7]; Surface s; uint16_t ids[3];} fixture={0};
    fixture.m=(Mesh){7,3,1,0};
    fixture.s.indices=3;
    memset(layouts,0,sizeof layouts);
    memset(layout_next,0,sizeof layout_next);
    Draw d={.kind=MEDIA_ACTOR,.mesh=&fixture.m};
    const ActorSpan *old[4];
    for(unsigned j=0;j<5;j++){
        // Find distinct offsets mapping to set zero.
        d.geometry_offset=j*0x0e70dcu;
        unsigned start=((d.geometry_offset*2654435761u)>>27);
        while(start!=0){d.geometry_offset++;start=(d.geometry_offset*2654435761u)>>27;}
        fixture.ids[0]=j;fixture.ids[1]=j+1;fixture.ids[2]=j+2;
        const ActorSpan *a=actor_spans(&d);
        assert(a&&a->lo==j&&a->hi==j+3);
        if(j<4){
            for(unsigned i=0;i<j;i++)assert(old[i]!=a&&old[i]->lo==i);
            old[j]=a;
        }else{
            assert(a==old[0]);
            for(unsigned i=1;i<4;i++)assert(old[i]->lo==i);
        }
    }
    memset(layouts,0,sizeof layouts);
    memset(layout_next,0,sizeof layout_next);
}
static void verify_span_bounds(void){
    SceneWeather old=lighting;
    float saved[16];memcpy(saved,m_view,sizeof saved);
    float lo[]={-5,-3,4},hi[]={-1,3,9};
    Draw d={0};
    lighting.lights=1;
    lighting.point[0]=(SceneLight){{0,0,4},1,{1,1,1}};
    assert(!all_in_front(&d)&&needs_point_light(&d));
    d.low=lo;d.high=hi;
    assert(needs_point_light(&d)); // exactly at the radius
    lighting.point[0].pos[0]=.01f;
    assert(!needs_point_light(&d));
    lighting.point[1]=(SceneLight){{-4,2,7},3,{.3f,1,1}};
    lighting.lights=2;
    assert(needs_point_light(&d));
    memset(m_view,0,sizeof saved);
    m_view[2]=-1;m_view[10]=1;
    assert(all_in_front(&d));
    m_view[14]=-5;
    assert(!all_in_front(&d));
    m_view[14]=-5+near_plane+.01f;
    assert(!all_in_front(&d));
    lighting=old;memcpy(m_view,saved,sizeof saved);
}
static void verify_sparse_controls(void){
    verify_span_bounds();
    // The first mapping deliberately exceeds the run budget. Its partial
    // list must be discarded and the next mapping may reuse the storage.
    enum { K=(ACTOR_RUNS/3+1)*3 };
    struct {Mesh mesh;PackedVertex raw[K*2];Surface pass[2];uint16_t ix[K+3];} a={0};
    a.mesh=(Mesh){2*K,K+3,2,0};
    for(unsigned i=0;i<2*K;i++)a.raw[i].p[2]=2;
    for(unsigned i=0;i<K;i++)a.ix[i]=i*2;
    a.ix[K]=1;a.ix[K+1]=3;a.ix[K+2]=5;
    a.pass[0].indices=K;
    a.pass[1]=(Surface){.first=K,.indices=3,.uv={1}};
    assert(mesh_indices(&a.mesh)==a.ix);
    Draw d={.kind=MEDIA_ACTOR,.mesh=&a.mesh,.geometry_offset=0xffffffffu};
    const ActorSpan *span=actor_spans(&d);
    assert(span&&!span[0].run&&span[1].run);
    const float identity[]={1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1};
    unsigned base=0;
    m_view[14]=0;
    gpu_next=5;
    assert(prepare_actor_span(&d,NULL,a.pass,identity,span[0],&base));
    assert(gpu_next==5+2*K-1);
    // Unused vertices behind the plane must not reject the second mapping.
    a.raw[2].p[2]=-2;
    gpu_next=vertex_limit-2;
    unsigned before=flushes;
    unsigned transformed=scene_stats[16];
    Vertex untouched;
    memset(&untouched,0xa5,sizeof untouched);
    memset(buffer+5,0xa5,5*sizeof *buffer);
    assert(prepare_actor_span(&d,NULL,a.pass+1,identity,span[1],&base));
    assert(flushes==before+1&&base==4&&gpu_next==10);
    assert(scene_stats[16]-transformed==3);
    for(unsigned j=5;j<10;j++)assert((!memcmp(buffer+j,&untouched,sizeof untouched))==(j%2==0));
    // A referenced vertex behind the plane rejects the entire group before
    // any upload, even when the first two runs were already transformed.
    a.raw[5].p[2]=-2;
    gpu_next=vertex_limit-2;
    assert(!prepare_actor_span(&d,NULL,a.pass+1,identity,span[1],&base));
    assert(flushes==before+1&&gpu_next==vertex_limit-2);
}
static void verify_actor_spans(const char *idx,const char *geo,int lights){
    FILE *a=fopen(idx,"rb"),*b=fopen(geo,"rb");
    assert(a&&b);
    unsigned h[4];
    assert(fread(h,4,4,a)==4&&!memcmp(h,"XA06",4)&&h[1]<=1024);
    assert(sizeof(ActorInfo)==200);
    static EqoaSkinNode bones[256];
    for(unsigned j=0;j<256;j++){
        float *m=&bones[j].blend.m[0][0];
        m[0]=m[5]=m[10]=m[15]=1;
        m[12]=j*.004f;m[13]=-j*.001f;
    }
    float matrix[16]={.92f,0,.23f,0,0,1.03f,0,0,-.23f,0,.92f,0,5,-2,31,1};
    unsigned total=0,fast=0,groups=0,negative=0,records=0;
    unsigned sparse=0,skipped=0,submitted=0;
    unsigned oversized=0,fallback=0;
    ticks=6014;lighting.light_dir[2]=.76f;m_view[10]=1;m_view[14]=100000.f;
    lighting.sun[0]=.96f;lighting.sun[1]=.4f;lighting.sun[2]=.22f;
    lighting.lights=lights;
    lighting.point[0]=(SceneLight){{8,9,20},.03f,{.4f,.2f,.5f}};
    lighting.point[1]=(SceneLight){{13,6,27},.12f,{.2f,.6f,.8f}};
    for(unsigned q=0;q<h[1];q++){
        ActorInfo info;
        assert(fread(&info,sizeof info,1,a)==1);
        if(!info.bytes)continue;
        Mesh *m=malloc(info.bytes);assert(m&&info.bytes>=sizeof *m);
        assert(!fseek(b,info.offset,SEEK_SET)&&fread(m,info.bytes,1,b)==1);
        if(!m->vertices){free(m);continue;}
        ++records;
        const Surface *s=surfaces(m);
        const uint16_t *ix=mesh_indices(m);
        assert((uint8_t*)(ix+m->indices)<=(uint8_t*)m+info.bytes);
        unsigned highest=0;
        for(unsigned i=0;i<m->passes;i++)if(s[i].lod!=255&&s[i].lod>highest)highest=s[i].lod;
        assert(highest<16);
        for(unsigned lod=0;lod<=highest;lod++){
            Draw d={.kind=MEDIA_ACTOR,.mesh=m,.pose=bones,.bones=256,.lod=lod,.geometry_offset=info.offset};
            const ActorSpan *spans=actor_spans(&d);
            assert(spans==actor_spans(&d));
            unsigned group=0,base=0,clipped=0;
            int direct=0;
            for(unsigned i=0;i<m->passes;i++){
                const Surface *p=s+i;
                if(!p->indices||(p->lod!=255&&p->lod!=lod)){assert(!spans||!spans[i].group);continue;}
                total+=p->indices;
                assert(spans);
                assert(spans[i].group);
                if(group!=spans[i].group){
                    group=spans[i].group;groups++;
                    ActorSpan span=spans[group-1];
                    unsigned n=span.hi-span.lo,used=0;
                    assert(n&&span.lo<span.hi&&span.hi<=m->vertices);
                    // The oracle tracks the complete source range, even when
                    // it is too large to fit in the console's pose buffer.
                    static uint8_t marked[65536];
                    memset(marked,0,n);
                    for(unsigned k=i;k<m->passes;k++)if(spans[k].group==group){
                        for(unsigned j=s[k].first;j<s[k].first+s[k].indices;j++){
                            unsigned off=ix[j]-span.lo;
                            assert(off<n);
                            if(!marked[off]){marked[off]=1;used++;}
                        }
                    }
                    assert(marked[0]&&marked[n-1]);
                    if(n>POSE_CACHE){
                        assert(!span.run);
                        unsigned start=gpu_next=vertex_limit-2,before=scene_stats[16],wrapped=flushes;
                        unsigned uploads=bulk_calls;
                        base=~0u;
                        direct=prepare_actor_span(&d,NULL,p,matrix,span,&base);
                        assert(!direct&&base==~0u&&gpu_next==start&&flushes==wrapped);
                        assert(scene_stats[16]==before&&uploads==bulk_calls);
                        printf("Actor %08x LOD %u group %u: %u > %u vertices, triangle fallback.\n",
                               info.id,lod,group,n,POSE_CACHE);
                        ++oversized;
                        clipped+=p->indices;
                        continue;
                    }
                    assert(!!span.run==(used<n));
                    unsigned start=gpu_next=groups%2?5:65536-n;
                    Vertex untouched;
                    memset(&untouched,0xa5,sizeof untouched);
                    memset(buffer+start,0xa5,n*sizeof *buffer);
                    unsigned before=scene_stats[16];
                    m_view[14]=-100000.f;
                    assert(!prepare_actor_span(&d,NULL,p,matrix,span,&base));
                    assert(start==gpu_next);
                    m_view[14]=100000.f;
                    direct=prepare_actor_span(&d,NULL,p,matrix,span,&base);
                    assert(direct&&gpu_next==start+n&&scene_stats[16]-before==used);
                    for(unsigned k=0;k<n;k++)if(!marked[k])
                        assert(!memcmp(buffer+start+k,&untouched,sizeof untouched));
                    submitted+=used;skipped+=n-used;sparse+=used<n;
                    if(direct&&span.lo>start)negative++;
                }
                if(!direct){clipped+=p->indices;continue;}
                fast+=p->indices;
                writes=0;
                assert(p->indices<65536);
                draw_short_indices(ix+p->first,p->indices,base);
                assert(writes==p->indices);
                for(unsigned j=0;j<p->indices;j++){
                    unsigned id=ix[p->first+j];
                    assert(data[j]==base+id&&data[j]<gpu_next&&data[j]>=5);
                    const PackedVertex *source=packed_at(m,id);
                    Vertex want;
                    scalar_pose(&want,source,&d);want.normal[3]=1;
                    scalar_transform(&want,matrix);
                    vertex_light(&want,source,&d);
                    for(int k=0;k<2;k++)want.texcoord[k]=source->uv[0]*p->uv[k]+source->uv[1]*p->uv[k+2]+checked_translation(p,k);
                    assert(!memcmp(&want,&buffer[data[j]],sizeof want));
                }
            }
            if(clipped){verify_fallback_draw(d,clipped);fallback+=clipped;}
        }
        free(m);
    }
    fclose(a);fclose(b);
    printf("%d point lights, %u actors, %u UV ranges, %u negative displacements. %u direct + %u fallback (%u oversized) / %u indexed vertices checked.\n",lights,records,groups,negative,fast,fallback,oversized,total);
    printf("%u sparse ranges, %u vertices emitted, %u unused transforms and uploads skipped.\n",sparse,submitted,skipped);
    assert(fast&&fast+fallback==total&&negative);
    // The rebuilt pack may contain only dense ranges. Always exercise both
    // the sparse-hole path and exhausted run storage on the explicit fixture.
    assert(!!sparse==!!skipped);
    verify_sparse_controls();
    gpu_next=0;flushes=0;m_view[14]=0;lighting=(SceneWeather){0};ticks=0;
}
