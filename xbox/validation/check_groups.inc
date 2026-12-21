// Check the real group scheduler and command writer against an independent
// ordering oracle. Track which material each submitted index actually used.
static unsigned rng_group=0x24731003;
static unsigned roll(void){
    rng_group^=rng_group<<13;rng_group^=rng_group>>17;rng_group^=rng_group<<5;
    return rng_group;
}
static float unit_group(void){return ((int)(roll()%200001)-100000)/100000.f;}
static void verify_tile_range(void){
    for(unsigned t=0;t<10000;t++){
        float m[16],lo[3],hi[3];
        for(unsigned i=0;i<16;i++)m[i]=unit_group()*2;
        for(unsigned k=0;k<3;k++){
            lo[k]=unit_group()*24000.f;
            hi[k]=lo[k]+100*fabsf(unit_group());
        }
        for(unsigned k=0;k<4;++k){
            m[12+k]=-(m[k]*lo[0]+m[k+4]*lo[1]+m[k+8]*lo[2])+unit_group()*180.f;
        }
        m[15]+=245;
        TileRange b=projected_range(m,lo,hi);
        assert(b.left<=b.right&&b.right<16&&b.top<=b.bottom&&b.bottom<12);
        for(unsigned k=0;k<32;k++){
            double v[3],clip[4];
            for(unsigned j=0;j<3;j++){
                float f=k<8?(float)((k>>j)&1):fabsf(unit_group());
                v[j]=lo[j]+(hi[j]-lo[j])*f;
            }
            for(unsigned j=0;j<4;j++)clip[j]=v[0]*m[j]+v[1]*m[4+j]+v[2]*m[8+j]+m[12+j];
            if(clip[3]<=0)continue;
            double x=320+320*clip[0]/clip[3],y=240+224*clip[1]/clip[3];
            if(x<0||x>=640||y<0||y>=480)continue;
            assert((unsigned)(x/40)>=b.left&&(unsigned)(x/40)<=b.right);
            assert((unsigned)(y/40)>=b.top&&(unsigned)(y/40)<=b.bottom);
        }
    }
    float m[16]={0},lo[3]={-1,-1,-1},hi[3]={1,1,1};
    m[11]=1;
    TileRange full=projected_range(m,lo,hi);
    assert(!full.left&&!full.top&&full.right==15&&full.bottom==11);
    m[11]=NAN;full=projected_range(m,lo,hi);
    assert(!full.left&&!full.top&&full.right==15&&full.bottom==11);
}
static void verify_groups(void){
    verify_tile_range();
    RwlFrame camera={0};
    camera.portrait=1;start_world_groups(&camera);assert(!schedule.enabled);
    camera.portrait=0;start_world_groups(&camera);assert(schedule.enabled);
    enum {count=8192};
    static TileRange boxes[count];
    static unsigned variants[count],seen[count];
    static const uint16_t indices[]={0,1,2};
    unsigned moved=0,draws=0;
    recording_groups=1;
    for(unsigned trial=0;trial<16;trial++){
        materials=writes=0;
        memset(seen,0,sizeof seen);
        unsigned top[12][16]={{0}};
        for(unsigned i=0;i<count;i++){
            unsigned v=variants[i]=roll()%17;
            // Include repeats and hash collisions across state changes.
            Surface s={.indices=3,.texture=v%3,.offset=v%3*4096,.bytes=4096,
                       .width=32,.height=32,.mips=1,.blend=v%5,.alpha=v&1};
            s.rgba[1]=v;
            unsigned x=roll()%16,y=roll()%12;
            unsigned dx=roll()%4,dy=roll()%3;
            boxes[i]=(TileRange){x,x+dx<16?x+dx:15,y,y+dy<12?y+dy:11};
            if(i%53==0)boxes[i]=(TileRange){0,15,0,11};
            queue_world(&s,indices,i*3+5,0xffffffffu,boxes[i]);
            memset(&s,0xcc,sizeof s);
            if(i%311==0)clear_scenery();
        }
        video_world_done();
        assert(!inside_group&&writes==count*3&&materials<=count);
        draws+=materials;
        for(unsigned j=0;j<count;j++){
            unsigned base=data[3*j],id=(base-5)/3;
            assert(id<count&&base==id*3+5&&!seen[id]++);
            for(unsigned k=0;k<3;++k){
                assert(data[j*3+k]==base+k&&tags[j*3+k]==variants[id]);
            }
            if(id!=j)moved++;
            TileRange b=boxes[id];
            for(unsigned y=b.top;y<=b.bottom;y++)for(unsigned x=b.left;x<=b.right;x++){
                assert(top[y][x]<=id);
                top[y][x]=id+1;
            }
        }
    }
    assert(moved>100&&draws<count*16);
    // Explicitly vary every state field, including alpha and palette.
    Surface a={0};
    WorldGroup g={0};g.pass=a;
    assert(same_world_material(&g,&a,0)&&!same_world_material(&g,&a,1));
    for(unsigned i=8;i<40;i++){
        if(i>=28&&i<32)continue;
        Surface b=a;
        ((unsigned char*)&b)[i]=1;
        assert(!same_world_material(&g,&b,0));
    }
    // Force multiple command blocks in a group including a primitive split.
    static uint16_t long_pass[1203];
    for(unsigned k=0;k<1203;k++)long_pass[k]=k;
    writes=materials=0;a.indices=1203;
    for(unsigned i=0;i<49;i++)queue_world(&a,long_pass,i*1203,0xffffffffu,(TileRange){2,8,1,6});
    video_world_done();
    assert(materials==1&&!inside_group&&writes==1203*49);
    for(unsigned i=0;i<writes;i++)assert(data[i]==i);
    recording_groups=0;start_world_groups(NULL);
    writes=materials=0;
    printf("%u grouped test draws, %u material binds, %u moved. All tile orders and 320000 projected points checked. Storage %zu bytes.\n",
           count*16,draws,moved,sizeof schedule);
}
