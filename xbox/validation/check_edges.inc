// Reproduce the field coordinate scale in adjacent triangles. Their local
// index order is reversed. A snapped UV seam may differ in attributes, but
// only if the two source vertices on the two faces actually differ.
static void verify_edges(void){
    uint32_t rng=948117;
    unsigned old_pos=0,old_uv=0;
    for(unsigned i=0;i<120000;i++){
        float plane=i%2?.1f:.125f;
        rng=rng*1664525u+1013904223u;
        float x=(rng%2100000)*.01f;
        float y=((int)(rng%50000)-24000)*.01f;
        rng=rng*1664525u+1013904223u;
        float dz=(rng%300000+1)*.0001f;
        float za=plane-dz;
        float zb=plane+(i%5==0?0.f:(i%3==0?dz:(float)(rng%180000+1)*.0001f));
        Vertex a={{x,y,za},{.003f,.25f,1.f,.9f},{-2.33496f,-1.36914f}};
        Vertex b={{x+dz,y-dz*2,zb},{1.f,.6f,.01f,0.f},{3.33496f,2.05566f}};
        Vertex l=near_edge(&a,za,&b,zb,plane),r=near_edge(&b,zb,&a,za,plane);
        assert(!memcmp(&l,&r,sizeof l));
        if(plane==zb)assert(!memcmp(&l,&b,sizeof l));
        double t=((double)plane-za)/((double)zb-za);
        assert(fabs(l.pos[0]-((double)a.pos[0]+t*((double)b.pos[0]-a.pos[0])))<.0011);
        assert(fabs(l.pos[2]-plane)<.000004);
        assert(fabs(l.normal[3]-((double)a.normal[3]+t*((double)b.normal[3]-a.normal[3])))<.000001);
        assert(fabs(l.texcoord[0]-((double)a.texcoord[0]+t*((double)b.texcoord[0]-a.texcoord[0])))<.000001);
        float f=(plane-za)/(zb-za),g=(plane-zb)/(za-zb);
        for(int k=0;k<3;k++){
            if(a.pos[k]+(b.pos[k]-a.pos[k])*f!=b.pos[k]+(a.pos[k]-b.pos[k])*g){
                old_pos++;break;
            }
        }
        old_uv+=a.texcoord[0]+(b.texcoord[0]-a.texcoord[0])*f!=
                b.texcoord[0]+(a.texcoord[0]-b.texcoord[0])*g;
    }
    assert(old_pos&&old_uv);
    printf("shared edges 120000 exact in both directions, previous position disagreements %u and U disagreements %u\n",old_pos,old_uv);
}
