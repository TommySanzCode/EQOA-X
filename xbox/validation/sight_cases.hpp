#pragma once
// Host checks. A separate double precision oracle walks triangles in world
// space. The Xbox implementation instead transforms a ray to local space.
#include "sight.hpp"
#include <vector>
#include <algorithm>
#include <cassert>
namespace sight_test {
struct V {double x,y,z;};
V vec(const float *v){return {v[0],v[1],v[2]};}
V operator-(V a,V b){return {a.x-b.x,a.y-b.y,a.z-b.z};}
V operator+(V a,V b){return {a.x+b.x,a.y+b.y,a.z+b.z};}
V operator*(V a,double b){return {a.x*b,a.y*b,a.z*b};}
double dot(V a,V b){return a.x*b.x+a.y*b.y+a.z*b.z;}
V cross(V a,V b){return {a.y*b.z-a.z*b.y,a.z*b.x-a.x*b.z,a.x*b.y-a.y*b.x};}
struct Face {V a,b,c,n;};
std::vector<Face> faces;
V eye,forward;
double clip;
bool collect;
void record(const Draw &d){
    if(!collect||d.kind!=MEDIA_WORLD||d.mesh->skinned)return;
    const Place &p=*d.place;
    const Mesh *m=d.mesh;
    const uint16_t *ix=mesh_indices(m);
    const double scale=p.scale>0?p.scale:1;
    auto vertex=[&](unsigned i){
        V v=vec(packed_at(m,ix[i])->p);
        return vec(p.pos)+V{v.x*cos(double(p.yaw))+v.z*sin(double(p.yaw)),v.y,
                              v.z*cos(double(p.yaw))-v.x*sin(double(p.yaw))}*scale;
    };
    for(unsigned j=0;j<m->passes;j++){
        const Surface &s=surfaces(m)[j];
        if(s.layer||s.alpha||s.blend||(s.lod!=255&&s.lod!=0))continue;
        for(unsigned i=s.first;i+2<s.first+s.indices;i+=3){
            V a=vertex(i),b=vertex(i+1),c=vertex(i+2);
            V n=cross(b-a,c-a);
            if(dot(n,n)>1e-20)faces.push_back({a,b,c,n});
        }
    }
}
bool covered(V target){
    const V delta=target-eye;
    double z=dot(delta,forward);
    if(z<=clip+.04)return false;
    for(auto &tri:faces){
        double denom=dot(tri.n,delta);
        if(denom>-1e-7)continue;
        double t=dot(tri.n,tri.a-eye)/denom;
        if(t*z<=clip+.002||t*z>=z-.035)continue;
        V p=eye+delta*t;
        if(dot(tri.n,cross(tri.b-tri.a,p-tri.a))<0)continue;
        if(dot(tri.n,cross(tri.c-tri.b,p-tri.b))<0)continue;
        if(dot(tri.n,cross(tri.a-tri.c,p-tri.c))<0)continue;
        return true;
    }
    return false;
}
void unit(){
    using P=sight::Point;
    using S=sight::Segment;
    const P e{0,1,0},f{0,0,1},end{0,1,10};
    auto ray=S::camera(e,end,f,.1f);
    float lo[]={-1,0,0},hi[]={1,2,8};
    assert(ray.box(lo,hi));
    hi[0]=-.01f;assert(!ray.box(lo,hi));
    for(float z:{-2.f,0.f,.03f,.2f,1.f,5.f,9.f,9.99f,10.f,10.1f}){
        P a{-1,0,z},b{1,0,z},c{0,2,z};
        bool blocked=z>.1f&&z<9.965f;
        assert(!ray.triangle(a,b,c)&&ray.triangle(c,b,a)==blocked);
        assert(!ray.triangle(a,a,c));
        assert(!ray.triangle({.1f,0,z},b,{.2f,2,z}));
    }
    struct Piece {Mesh m;PackedVertex pos[3];Surface pass;uint16_t ix[3];};
    Piece data{};
    data.m={3,3,1,0};
    data.pass.indices=3;
    data.pos[0].p[0]=-1;
    data.pos[1].p[0]=1;
    data.pos[2].p[1]=2;
    data.ix[1]=2;data.ix[2]=1;
    Place p{};p.pos[2]=2;p.scale=1;
    auto local=ray.local(p,0,1);
    assert(local.solid(&data.m)&&!local.solid(nullptr));
    for(auto flag:{&data.pass.alpha,&data.pass.blend,&data.pass.layer,&data.pass.lod}){
        *flag=1;assert(!local.solid(&data.m));*flag=0;
    }
    data.ix[2]=3;assert(!local.solid(&data.m));
    data.ix[2]=1;data.pass.lod=255;
    p.scale=2;p.pos[0]=.25f;
    assert(ray.local(p,1.f,sqrtf(3)).solid(&data.m));
    p.pos[0]=10;
    assert(!ray.local(p,1.f,sqrtf(3)).solid(&data.m));
    puts("Sight geometry controls passed");
}
unsigned queries,misses,hidden,partial;
void test(const float *from,const float *to){
    float high[]={to[0],to[1]+2,to[2]};
    V point=vec(to),up=vec(high)-point;
    bool top=covered(point+up*.79),middle=covered(point+up*.51);
    bool got=media_name_hidden(from,high,to,(float)clip);
    if((top&&middle)!=got){
        if(misses<6)printf("Mismatch at %.4f %.4f %.4f top %d mid %d got %d\n",to[0],to[1],to[2],top,middle,got);
        ++misses;
    }
    queries++;hidden+=got;partial+=(top!=middle);
}
void run(const char *name){
    unsigned char data[22808];
    FILE *f=fopen(name,"rb");
    assert(f&&fread(data,1,sizeof data,f)==sizeof data&&fgetc(f)==EOF);fclose(f);
    auto word=[&](unsigned offset){unsigned a;memcpy(&a,data+offset,4);return a;};
    assert(word(0)==0x31464358&&word(4)==sizeof data&&word(8)==word(sizeof data-4)&&word(12)<=64);
    RwlFrame view{};
    // Stop before any pointer fields, whose width differs on the host.
    memcpy(&view,data+24,240);
    auto from=view.camera_origin;
    assert(media_open_world(word(16),view.walker));
    faces.clear();collect=true;
    eye=vec(from);forward={view.combined[3],view.combined[7],view.combined[11]};clip=view.near_value;
    media_render(from,view.combined,view.far_value);
    collect=false;
    assert(!faces.empty());
    unsigned a=queries,h=hidden;
    for(unsigned j=0;j<word(12);j++){
        float at[3];memcpy(at,data+(sizeof data-4-64*344)+344*j+12,sizeof at);
        V v=vec(at)-eye;
        if(dot(v,v)<=22*22&&dot(v,forward)>0)test(from,at);
    }
    printf("View %u, %zu solid triangles, %u nearby actor rays, %u names hidden\n",
           word(8),faces.size(),queries-a,hidden-h);
    for(int d=1;d<=21;d++){
        for(int i=-5;i<=5;i++){
            double dx=d+.103,dz=(.112*i+.013)*d;
            float p[]={float(eye.x+dx*forward.x-dz*forward.z),view.walker[1],
                       float(eye.z+dx*forward.z+dz*forward.x)};
            if(dx*dx+dz*dz<=22*22)test(from,p);
        }
    }
}
int check(int n,char **cases){
    unit();
    for(int i=0;i<n;i++)run(cases[i]);
    printf("%u checks, %u hidden, %u partially blocked, %u discrepancies\n",queries,hidden,partial,misses);
    return n&&(!queries||!hidden||!partial||hidden==queries||misses);
}
}
