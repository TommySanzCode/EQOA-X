// Evaluate mapped texels per model unit analytically, without a camera or a
// baked derivative from one particular render. Input is the verified client media.
#include "media.h"
#include "apply_lod.hpp"
#include <cassert>
#include <cstring>
#include <cmath>
#include <cstdio>
#include <string>
#include <vector>
#include <algorithm>
using namespace std;
struct Point{
    double x,y,z;
    Point operator-(Point b)const{return {x-b.x,y-b.y,z-b.z};}
    Point operator*(double f)const{return {x*f,y*f,z*f};}
    double dot(Point b)const{return x*b.x+y*b.y+z*b.z;}
    Point cross(Point b)const{return {y*b.z-z*b.y,z*b.x-x*b.z,x*b.y-y*b.x};}
    double length()const{return sqrt(dot(*this));}
};
struct Entry {
    unsigned world,mesh,pass,texture,mode;
    float rms,mean,low,high,geometric,tilt;
};
static_assert(sizeof(Entry)==44);
static void measure(FILE *out,unsigned world,unsigned at,const Mesh *m){
    const uint16_t *ix=mesh_indices(m);
    for(unsigned j=0;j<m->passes;j++){
        const Surface &s=surfaces(m)[j];
        if(!s.bytes||!s.indices||s.mips<2)continue;
        assert((s.flags&128)&&s.indices%3==0&&s.first+s.indices<=m->indices);
        unsigned pos=at+unsigned((const unsigned char*)&s-(const unsigned char*)m);
        const unsigned mode=(s.flags&127)|(s.mips<<8)|(s.blend<<12)|(!!s.alpha<<16)|
               (s.wrap<<18)|(s.layer<<20)|((!!s.scroll[0]||!!s.scroll[1])<<28)|(!!m->skinned<<29);
        double area=0,uvArea=0,sum=0,sq=0,low=1.e40,high=0,up=0;
        for(unsigned i=s.first;i<s.first+s.indices;i+=3){
            Point p[3];
            double u[3],v[3];
            for(unsigned k=0;k<3;k++){
                assert(ix[i+k]<m->vertices);
                const auto *a=packed_at(m,ix[i+k]);
                p[k]={a->p[0],a->p[1],a->p[2]};
                const auto *b=s.uv;
                u[k]=(double(a->uv[0])*b[0]+double(a->uv[1])*b[2])*s.width;
                v[k]=(double(a->uv[0])*b[1]+double(a->uv[1])*b[3])*s.height;
            }
            Point ab=p[1]-p[0],ac=p[2]-p[0],n=ab.cross(ac);
            double w=n.length();
            if(w<1e-10)continue;
            const double du1=u[1]-u[0],du2=u[2]-u[0],dv1=v[1]-v[0],dv2=v[2]-v[0];
            Point gu=(ac*du1-ab*du2)*(1/w),gv=(ac*dv1-ab*dv2)*(1/w);
            const double a=gu.dot(gu),b=gu.dot(gv),c=gv.dot(gv);
            const double rho=sqrt(.5*(a+c+sqrt((a-c)*(a-c)+4*b*b)));
            area+=w;sum+=rho*w;sq+=rho*rho*w;up+=fabs(n.y);
            low=min(low,rho);high=max(high,rho);
            uvArea+=abs(du1*dv2-du2*dv1);
        }
        if(!area){area=1;low=0;}
        Entry e={world,at,pos,s.texture,mode,float(sqrt(sq/area)),float(sum/area),float(low),
                 float(high),float(sqrt(uvArea/area)),float(up/area)};
        assert(isfinite(e.rms)&&isfinite(e.high)&&fwrite(&e,sizeof e,1,out)==1);
    }
}

int main(int argc,char **argv){
    using namespace layer_lod;
    assert(argc==3);
    FILE *out=fopen(argv[2],"wb");
    assert(out);
    for(unsigned w=0;w<layer_lod::count;w++){
        FILE *f=fopen((string(argv[1])+"/w"+to_string(w)+".geo").c_str(),"rb");
        assert(f);
        unsigned at=0;
        Mesh h;
        vector<uint32_t> storage;
        while(fread(&h,sizeof h,1,f)){
            const unsigned n=sizeof h+h.vertices*mesh_stride(&h)+h.passes*72+((h.indices*2+3)&~3);
            assert(h.vertices<65536&&n<=geo_bytes[w]-at&&n>=sizeof h);
            storage.resize(n/4);
            memcpy(storage.data(),&h,sizeof h);
            assert(fread(storage.data()+4,1,n-sizeof h,f)==n-sizeof h);
            auto *m=reinterpret_cast<Mesh*>(storage.data());
            install(m,w,geo_bytes[w],at,n);
            measure(out,w,at,m);
            at+=n;
        }
        assert(at==geo_bytes[w]&&feof(f));
        fclose(f);
    }
    assert(!fclose(out));
}
