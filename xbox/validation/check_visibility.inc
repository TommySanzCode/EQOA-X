// Exercise the same camera and winding decisions as the field renderer.
static void check_visibility(){
    float m[]={1,0,0,0, 0,1,0,0, 0,0,1,0, 0,0,0,1};
    for(int sign:{-1,1}){
        float border[]={0,sign*1.03f,0};
        float beyond[]={0,sign*1.10f,0};
        auto &f=frustum::camera(m,true);
        assert(f.box(border,border)&&f.sphere(border,0));
        assert(!f.box(beyond,beyond)&&!f.sphere(beyond,0));
        assert(f.box(beyond,beyond,.031f)&&f.sphere(beyond,.031f));
        auto &portrait=frustum::camera(m,false);
        assert(!portrait.box(border,border)&&!portrait.sphere(border,0));
    }
    float p[]={0,0,0};
    assert(frustum::camera(m,true).box(p,p));
    m[12]=1.1f;
    assert(!frustum::camera(m,true).box(p,p)); // same pointer, different camera
    m[12]=0;m[11]=-1;m[15]=0;
    struct TestWall{
        Mesh mesh;
        PackedVertex v[3];
        Surface s;
        uint16_t ix[3];
    } wall{};
    wall.mesh={3,3,1,0};
    wall.v[0].p[0]=-2;wall.v[0].p[1]=-2;
    wall.v[1].p[0]=2;wall.v[1].p[1]=-2;
    wall.v[2].p[1]=2;
    for(auto &v:wall.v)v.p[2]=-3;
    wall.s.indices=3;wall.s.bytes=256;
    wall.ix[1]=1;wall.ix[2]=2;
    assert(mesh_indices(&wall.mesh)==wall.ix);
    auto ray=sight::Segment::camera({0,0,0},{0,0,-6},{0,0,-1},.1f);
    float behind[]={0,0,-6},close[]={0,0,-3.02f};
    occlusion::Map map{};
    for(unsigned mode=0;mode<5;++mode){
        map.reset(m,true);
        wall.s.blend=mode==2;wall.s.alpha=mode==3;wall.s.layer=mode==4;
        wall.ix[1]=mode==1?2:1;wall.ix[2]=mode==1?1:2;
        map.add(Place{},&wall.mesh,0,1);
        assert(map.hidden(behind,behind)==(mode==0));
        assert(!map.hidden(close,close));
        assert(ray.solid(&wall.mesh)==(mode==0));
    }
    puts("Visibility passed for scanout margins, portraits, camera changes, depth and wall faces.");
}
