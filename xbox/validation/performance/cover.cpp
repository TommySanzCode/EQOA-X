// Exercise the production edge walk without any external assets.
#include <cassert>
#include <cstdio>
#include "actor_cover.hpp"
struct Wall {
    Mesh m{6,6,2,0};
    PackedVertex p[6]{};
    Surface s[2]{};
    uint16_t ix[6]={0,1,2,3,4,5};
    Wall(){
        const float corners[][3]={
            {-3,-3,8},{3,-3,8},{3,3,8},
            {3,3,8},{-3,3,8},{-3,-3,8}
        };
        for(unsigned i=0;i<6;i++)memcpy(p[i].p,corners[i],12);
        for(int j=0;j<2;j++){
            s[j].first=3*j;s[j].indices=3;s[j].bytes=1024;s[j].lod=255;
        }
    }
};
int main(){
    actor_cover::Field f{};
    occlusion::Map camera{};
    float m[16]={};m[0]=m[5]=m[11]=1;
    camera.reset(m,true);
    Place at{};at.scale=1;
    Wall wall{};
    assert(surfaces(&wall.m)==wall.s&&mesh_indices(&wall.m)==wall.ix);
    unsigned key=1;
    auto load=[&](){
        f.begin();
        f.add(camera,at,0,1,&wall.m,key++,sizeof wall);
    };
    const occlusion::Extent whole{-40,-30,40,30,10};
    load();
    // Neither triangle alone contains this box. Exact seam positions
    // must connect across two distinct material passes and vertex IDs.
    assert(f.count==2&&f.hidden(whole));
    assert(!f.hidden({-40,-30,40,30,8.10f}));
    assert(!f.hidden({-40,-30,119,30,10}));
    assert(!f.hidden({-40,-30,40,84,10}));
    assert(!f.hidden({-40,-30,40,30,4}));
    f.serial=65535;
    assert(f.hidden(whole));
    f.generation=65534;load();assert(f.hidden(whole));
    wall.p[3].p[0]-=.0001f;
    load();assert(!f.hidden(whole));
    wall=Wall{};wall.s[1].alpha=1;load();assert(!f.hidden(whole));
    wall=Wall{};wall.s[1].blend=1;load();assert(!f.hidden(whole));
    wall=Wall{};wall.s[1].layer=1;load();assert(!f.hidden(whole));
    wall=Wall{};wall.s[1].bytes=0;load();assert(!f.hidden(whole));
    wall=Wall{};wall.s[1].lod=1;load();assert(!f.hidden(whole));
    wall=Wall{};wall.ix[3]=27;load();assert(!f.hidden(whole));
    wall=Wall{};wall.m.skinned=1;load();assert(!f.hidden(whole));
    wall=Wall{};wall.ix[3]=5;wall.ix[5]=3;load();assert(!f.hidden(whole));
    wall=Wall{};at.pos[2]=-7.6f;load();assert(!f.hidden(whole));
    at.pos[2]=0;f.cache.reset();f.begin();f.budget=1;
    f.add(camera,at,0,1,&wall.m,key++,sizeof wall);assert(!f.hidden(whole));
    f.begin();assert(!f.hidden(whole));
    f.cache.scan=0;f.add(camera,at,0,1,&wall.m,key++,sizeof wall);
    assert(!f.hidden(whole));
    load();assert(f.hidden(whole));
    // New placement of a previously seen mesh must be reprojected.
    f.begin();at.pos[0]=4;
    f.add(camera,at,0,1,&wall.m,key-1,sizeof wall);
    assert(!f.hidden(whole));
    printf("PASS complete cover, seams, boundaries, uncertain depth, alpha, budget and reuse. %zu static bytes.\n",sizeof f);
}
