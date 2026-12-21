// A patch of ground cover is already sorted back to front. Build the
// transformed vertices in the shared CPU work area. Keep adjacent equal
// materials together, without reordering plants or borrowing mesh pointers.
// The 4th color component carries the distance fade through field.vp. The
// original meshes have full material alpha and no emissive alpha.
typedef struct {
    unsigned vertices,indices,count;
    struct { Surface surface; unsigned first,end; } ranges[24];
} GroundBatch;
static GroundBatch ground_batch;

void video_ground_done(void){
    GroundBatch *b=&ground_batch;
    if(!b->count)return;
    static const Place white_plant={.color={255,255,255,255}};
    drawing_mesh=1;
    vertex_stride(sizeof(Vertex));
    vertex_page();
    if(gpu_next+b->vertices>vertex_limit)wait_and_wrap();
    memcpy(gpu+gpu_next,model,b->vertices*sizeof(Vertex));
    for(unsigned i=0;i<b->indices;i++)frame_index_words[i]+=gpu_next;
    gpu_next+=b->vertices;
    __asm__ __volatile__("sfence" ::: "memory");
    for(unsigned i=0;i<b->count;i++){
        material(MEDIA_FLORA,&b->ranges[i].surface,&white_plant,0xffffffffu,NULL);
        draw_index_range(b->ranges[i].first,b->ranges[i].end-b->ranges[i].first);
    }
    scene_stats[12]+=b->count;
    scene_stats[13]+=b->indices/3;
    scene_stats[16]+=b->vertices;
    b->vertices=b->indices=b->count=0;
}

// Near-plane crossings use the unchanged triangle clipper. The checks
// also leave future animated, multi-layer or scrolling models on that path.
static int queue_plant(const Draw *d){
    const Mesh *m=d->mesh;
    if(!d->mount||m->skinned||m->passes!=1||(m->vertices!=4&&m->vertices!=8)||
       m->indices!=3*m->vertices||skip_pass(d,0)||(d->tint&0xffffff)!=0xffffff)return 0;
    const Surface *s=surfaces(m);
    static const float identity[6]={1,0,0,1,0,0};
    if(s->blend!=3||s->rgba[3]!=255||s->first||s->indices!=m->indices||
       (s->lod!=255&&s->lod!=d->lod)||s->scroll[0]||s->scroll[1])return 0;
    for(unsigned i=0;i<6;i++)if(s->uv[i]!=identity[i])return 0;
    const uint16_t *ix=mesh_indices(m);
    for(unsigned i=0;i<m->indices;i++)if(ix[i]>=m->vertices)return 0;
    GroundBatch *b=&ground_batch;
    // 96 vertices, at most 288 indices and 24 unique material runs.
    if(b->vertices+m->vertices>96)video_ground_done();
    Vertex *out=model+b->vertices;
    const float alpha=(d->tint>>24)/255.f;
    for(unsigned i=0;i<m->vertices;i++){
        const PackedVertex *in=packed_at(m,i);
        vertex_pose(out+i,in,d);
        if(!(camera_depth(out[i].pos)>=near_plane))return 0;
        vertex_light(out+i,in,d);
        out[i].normal[3]=alpha;
        memcpy(out[i].texcoord,in->uv,sizeof in->uv);
    }
    if(!b->count||memcmp(s,&b->ranges[b->count-1].surface,sizeof *s)){
        b->ranges[b->count].surface=*s;
        b->ranges[b->count++].first=b->indices;
    }
    for(unsigned i=0;i<m->indices;i++)frame_index_words[b->indices++]=ix[i]+b->vertices;
    b->ranges[b->count-1].end=b->indices;
    b->vertices+=m->vertices;
    scene_stats[15]++;
    return 1;
}
