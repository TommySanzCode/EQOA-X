// Run the real mask builder against a double-precision ray / surface oracle.
// Each accepted four-edge polygon is split on the true common edge. In each
// half, barycentric numerators and inverse depth are affine in screen x,y.
// Checking all vertices of the clipped polygon therefore checks its interior.
#include "occlusion.hpp"
#include <algorithm>
#include <cstddef>
#include <cassert>
#include <cstdio>
#include <random>
#include <vector>
using namespace occlusion;
struct Point {double x,y,z;};
using Poly=std::vector<Point>;
static unsigned accepted,inside,checked,crossing;
static double det(Point a,Point b,Point c){
    return a.x*(b.y*c.z-b.z*c.y)+a.y*(b.z*c.x-b.x*c.z)+a.z*(b.x*c.y-b.y*c.x);
}
template<class Plane>
static Poly clip(const Poly &p,Plane dist){
    Poly out;
    if(p.empty())return out;
    Point prev=p.back();
    double a=dist(prev);
    for(Point curr:p){
        double b=dist(curr);
        if((a>=0)!=(b>=0)){
            double t=a/(a-b);
            out.push_back({prev.x+t*(curr.x-prev.x),prev.y+t*(curr.y-prev.y),1});
        }
        if(b>=0)out.push_back(curr);
        prev=curr;a=b;
    }
    return out;
}
static void check_side(const Poly &poly,Point a,Point b,Point c,double bound){
    const double denom=det(a,b,c);
    assert(denom>0);
    auto part=clip(poly,[=](Point k){return det(a,b,k);});
    for(auto k:part){
        const double u=det(k,b,c)/denom,v=det(a,k,c)/denom,w=det(a,b,k)/denom;
        assert(std::min(u,std::min(v,w))>=-1.e-8);
        const double depth=1/(u+v+w);
        assert(depth>.1&&depth<bound);
        ++checked;
    }
}
struct Wall {
    Mesh mesh;
    PackedVertex vertices[4];
    Surface surface;
    uint16_t ix[6];
};
static_assert(offsetof(Wall,ix)==16+28*4+72);
static void exercise(unsigned seed,int invalid){
    std::mt19937 rng(seed);
    auto sample=[&](float a,float b){return std::uniform_real_distribution<float>(a,b)(rng);};
    Map map{};
    Wall wall{};
    wall.mesh={4,6,1,0};
    wall.surface.indices=6;wall.surface.bytes=2048;
    Place p{};
    p.scale=1;
    for(int test=0;test<60000;test++){
        float heading=sample(-3.14f,3.14f),side=sample(-3.14f,3.14f);
        float sn=std::sin(heading),cs=std::cos(heading),sh=std::sin(side),ch=std::cos(side);
        float x=sample(-2000,30000),y=sample(-20,4000),z=sample(-2000,30000);
        float m[16]={cs*1.345f,0,0,-sn, 0,1.92f,0,0, sn*1.345f,0,0,cs,
                     -(x*cs+z*sn)*1.345f,-y*1.92f,0,x*sn-z*cs};
        map.reset(m,true);
        p.pos[0]=x;p.pos[1]=y;p.pos[2]=z;
        p.scale=sample(.35f,2.2f);
        float scale=p.scale,os=sample(-3.14f,3.14f),ss=scale*std::sin(os),cc=scale*std::cos(os);
        Point truth[4];
        auto add=[&](int id,float x,float y,float depth){
            // Intentionally start at nonzero world coordinates and rotate
            // both camera and object. Projection in the oracle uses the
            // actual rounded input vertices and matrix, never Map::project.
            float tx=x*ch-y*sh,ty=x*sh+y*ch;
            float wx=tx*cs-sn*depth,wz=tx*sn+cs*depth;
            float *v=wall.vertices[id].p;
            v[0]=(wx*cc-wz*ss)/(scale*scale);
            v[1]=ty/scale;
            v[2]=(wx*ss+wz*cc)/(scale*scale);
            double a=p.pos[0]+double(cc)*v[0]+double(ss)*v[2];
            double b=p.pos[1]+double(scale)*v[1];
            double c=p.pos[2]-double(ss)*v[0]+double(cc)*v[2];
            truth[id]={(a*m[0]+c*m[8]+m[12])*320,(b*m[5]+m[13])*224,a*m[3]+c*m[11]+m[15]};
        };
        float u=sample(2.5f,23),v=sample(2.5f,23);
        float dx=sample(-.5f,.5f),dy=sample(-.4f,.4f);
        add(0,u*(dx-sample(.04f,1.f)),u*dy,u);
        add(1,v*(dx+sample(.04f,1.f)),v*dy,v);
        add(2,sample(-10,10),sample(2,20),sample(2.5f,24));
        float depth=sample(-20,.95f);
        add(3,sample(-14,14),-sample(.1f,24),depth);
        const uint16_t tri[]={0,1,2,1,0,3};
        for(int i=0;i<3;i++){
            wall.ix[i]=tri[(i+test)%3];
            wall.ix[i+3]=tri[3+(i+test/3)%3];
        }
        if(invalid)switch(test%7){
        case 0:wall.surface.blend=1;break;
        case 1:wall.surface.alpha=1;break;
        case 2:wall.surface.layer=1;break;
        case 3:wall.surface.lod=3;break;
        case 4:wall.surface.bytes=0;break;
        case 5:std::swap(wall.ix[3],wall.ix[4]);break;
        case 6:wall.ix[5]=4;break;
        }
        map.add(p,&wall.mesh,ss,cc);
        for(unsigned i=0;i<map.count;i++){
            const auto &mask=map.masks[i];
            if(mask.n!=4)continue;
            assert(!invalid);
            ++accepted;
            if(depth<0)++crossing;
            Poly box{{-321,-241,1},{321,-241,1},{321,241,1},{-321,241,1}};
            for(unsigned k=0;k<mask.n;k++){
                auto s=mask.sides[k];
                box=clip(box,[s](Point q){return s.x*q.x+s.y*q.y+s.c;});
            }
            if(box.empty())continue;
            ++inside;
            check_side(box,truth[0],truth[1],truth[2],mask.far_z+.125);
            check_side(box,truth[1],truth[0],truth[3],mask.far_z+.125);
        }
        wall.surface={};wall.surface.indices=6;wall.surface.bytes=2048;
    }
}
int main(){
    exercise(45321,0);exercise(71928,1);
    assert(accepted>10000&&inside>10000&&crossing>5000&&checked>50000);
    std::printf("120000 walls / %u joins / %u behind eye / %u on screen / %u polygon vertices checked\n",
                accepted,crossing,inside,checked);
}
