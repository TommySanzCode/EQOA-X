// Sparse runs through both the direct and grouped path. Include an odd
// tail, holes, partially fogged surfaces, a later shared layer, a negative
// base displacement and an almost full bank. Compare every attribute of
// every retained reference to a complete unscheduled draw.
static void verify_draw_runs(void){
    enum {COUNT=96*6+9,REFS=COUNT+99};
    static struct {Mesh mesh;PackedVertex raw[COUNT];Surface pass[2];uint16_t ix[REFS];} sample;
    static Vertex baseline[REFS];
    sample.mesh=(Mesh){COUNT,REFS,2,0};
    assert(sample.ix==mesh_indices(&sample.mesh));
    Place place={.scale=1};
    Draw request={.kind=MEDIA_WORLD,.mesh=&sample.mesh,.place=&place,.tint=0xffffffff};
    RwlFrame frame={0};
    frame.combined[0]=frame.combined[5]=frame.combined[11]=1;
    memset(m_view,0,sizeof m_view);m_view[10]=1;
    lighting=(SceneWeather){.ambient={.5f,.2f,.1f},.sun={.3f,.5f,.41f},.light_dir={0,1,0}};
    lighting.point[0]=(SceneLight){{2,2,15},.02f,{1,.69f,.36f}};
    for(unsigned k=0;k<COUNT;k++){
        sample.ix[k]=k;
        PackedVertex *v=sample.raw+k;
        unsigned part=k/96;
        v->p[0]=((part==0||part==2)?310.f:0.f)+(float)(k%3);
        v->p[1]=k*.001f;
        v->p[2]=(part==4||part==6)?115.f:10.f;
        if(part==5)v->p[2]=(k%3==0)?97.f:120.f;
        v->n[1]=127;v->light[3]=127;v->uv[0]=k*.0031f;v->uv[1]=-k*.0124f;
    }
    for(unsigned k=0;k<99;k++)sample.ix[COUNT+k]=k+96;
    unsigned original=vertex_limit;
    vertex_limit=2048;
    for(unsigned mode=0;mode<16;mode++){
        clear_scenery();
        sample.pass[0]=(Surface){.first=0,.indices=COUNT,.uv={1,0,0,1,0,0}};
        if(mode&1)sample.pass[0].scroll[0]=.13f;
        sample.pass[1]=sample.pass[0];sample.pass[1].first=COUNT;sample.pass[1].indices=99;
        if(mode&2)sample.pass[1].uv[1]=.21f;
        lighting.lights=(mode>>2)&1;
        lighting.clip_z=mode&8?96:0;
        schedule.enabled=0;writes=materials=0;gpu_next=stream_first(sizeof(LitVertex));
        assert(draw_scenery(&request,NULL));video_world_done();
        assert(writes==REFS);
        for(unsigned i=0;i<REFS;i++)baseline[i]=buffer[data[i]];
        for(unsigned visit=0;visit<3;visit++){
            start_world_groups(&frame);
            writes=materials=0;gpu_next=visit==1?vertex_limit-2:stream_first(sizeof(LitVertex));
            assert(draw_scenery(&request,NULL));video_world_done();
            unsigned out=0;
            for(unsigned k=0;k<REFS;k++){
                unsigned part=k<COUNT?k/96:k<COUNT+96?1:2;
                if(part==0||part==2||(lighting.clip_z>0&&(part==4||part==6)))continue;
                assert(out<writes&&data[out]<gpu_next);
                assert(!memcmp(&baseline[k],&buffer[data[out]],sizeof(Vertex)));
                ++out;
            }
            assert(out==writes);
        }
    }
    clear_scenery();schedule.enabled=0;vertex_limit=original;
    printf("PASS 48 sparse submissions matched the full vertex stream across clipping, fog, mapping, light and wrap changes.\n");
}
