// Offline sample of the rigid-world layers submitted by the real room walker.
// Approximate perspective derivatives and bilinear/trilinear alpha. No GPU
// bit identity, alpha-to-coverage, sky, characters or HUD are claimed.
#include "media.h"
#include "apply_lod.hpp"
#include <vector>
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <cmath>
#include <string>
#include <limits>
using namespace std;
struct V {
    double x,y,z;
    V operator+(V b)const{return {x+b.x,y+b.y,z+b.z};}
    V operator-(V b)const{return {x-b.x,y-b.y,z-b.z};}
    V operator*(double f)const{return {x*f,y*f,z*f};}
    double dot(V b)const{return x*b.x+y*b.y+z*b.z;}
    V cross(V b)const{return {y*b.z-z*b.y,z*b.x-x*b.z,x*b.y-y*b.x};}
    double size()const{return sqrt(dot(*this));}
    double pixel(double u,double v)const{return x*u+y*v+z;}
};
struct Vertex {V world,h;double u,v;};
struct Sample {
    unsigned view,pixel,mesh,layer,texture,mode;
    float depth,estimated,desired,normal_y,density,area,box,scale,tex_u,tex_v;
};
static_assert(sizeof(Sample)==64);
struct Ray { Sample hit[2];double z; };
static Ray grid[640*480];
static FILE *geo[7],*tex[7],*output;
static int step;
static unsigned view,world;
static double farPlane;
static unsigned address(int x,int n,bool clamp){
    return clamp?min(n-1,max(0,x)):(x&(n-1));
}
struct Texture {
    const Surface &pass;
    vector<unsigned char> data;
    double fetch(FILE *f,double u,double v,unsigned level){
        if(data.empty()){
            data.resize(pass.bytes);
            assert(fseek(f,pass.offset,SEEK_SET)==0&&fread(data.data(),1,pass.bytes,f)==pass.bytes);
        }
        unsigned w=pass.width,h=pass.height,start=1024;
        for(unsigned i=0;i<level;i++){start+=w*h;w=max(1u,w/2);h=max(1u,h/2);}
        assert(start+w*h<=data.size());
        double sx=w*u-.5,sy=h*v-.5;
        int x=int(floor(sx)),y=int(floor(sy));
        double xx=sx-x,yy=sy-y,alpha=0;
        for(int b=0;b<2;b++)for(int a=0;a<2;a++){
            unsigned ix=address(x+a,w,pass.wrap&1),iy=address(y+b,h,pass.wrap&2);
            unsigned n=0,k=0;
            for(unsigned shift=1;shift<w||shift<h;shift*=2){
                if(shift<w)n|=unsigned(bool(ix&shift))<<k++;
                if(shift<h)n|=unsigned(bool(iy&shift))<<k++;
            }
            alpha+=data[4*data[start+n]+3]*(a?xx:1-xx)*(b?yy:1-yy);
        }
        return alpha;
    }
    bool visible(double u,double v,double level){
        if(!pass.alpha)return true;
        const int a=int(floor(level)),b=int(ceil(level));
        double alpha=fetch(tex[world],u,v,a);
        if(b!=a)alpha+=(fetch(tex[world],u,v,b)-alpha)*(level-a);
        return alpha*pass.rgba[3]>=127.5*255;
    }
};
struct Bounds {
    int x0=640,y0=480,x1=0,y1=0;
    void include(V h){
        int x=int(clamp(h.x/h.z,0.,640.)),y=int(clamp(h.y/h.z,0.,480.));
        x0=min(x,x0);y0=min(y,y0);x1=max(x,x1);y1=max(y,y1);
    }
    void edge(V a,V b){
        if(a.z>=.1)include(a);
        if((a.z>=.1)!=(b.z>=.1))include(a+(b-a)*((.1-a.z)/(b.z-a.z)));
    }
};
static int first_sample(int a){return max(0,(a+step-1-step/2)/step)*step+step/2;}
static void triangle(Texture &map,const Vertex &a,const Vertex &b,const Vertex &c,
                     unsigned mesh,unsigned layer,unsigned kind,double scale,double box){
    const Surface &s=map.pass;
    Bounds bounds;
    bounds.edge(a.h,b.h);bounds.edge(b.h,c.h);bounds.edge(c.h,a.h);
    const int x0=first_sample(bounds.x0),y0=first_sample(bounds.y0);
    if(x0>bounds.x1||y0>bounds.y1||x0>=640||y0>=480)return;
    V h=b.h.cross(c.h);
    const double det=a.h.dot(h);
    if(det>=-1e-10)return;
    V x=h*(1/det),y=c.h.cross(a.h)*(1/det),z=a.h.cross(b.h)*(1/det);
    V q=x+y+z, pu=x*a.u+y*b.u+z*c.u, pv=x*a.v+y*b.v+z*c.v;
    V ab=b.world-a.world,ac=c.world-a.world,n=ab.cross(ac);
    const double area=n.size();
    if(area<1e-14)return;
    const double du1=(b.u-a.u)*s.width,du2=(c.u-a.u)*s.width;
    const double dv1=(b.v-a.v)*s.height,dv2=(c.v-a.v)*s.height;
    // Largest directional texture density on the face, before foreshortening.
    const V gu=(ac*du1-ab*du2)*(1/area),gv=(ac*dv1-ab*dv2)*(1/area);
    const double uu=gu.dot(gu),vv=gv.dot(gv),uv=gu.dot(gv);
    const double density=sqrt(.5*(uu+vv+sqrt((uu-vv)*(uu-vv)+4*uv*uv)));
    const unsigned mode=(s.flags&127)|(s.mips<<8)|(s.blend<<12)|(!!s.alpha<<16)|
                        (!!kind<<17)|(s.wrap<<18)|(s.layer<<20);
    for(int iy=y0;iy<=bounds.y1&&iy<480;iy+=step){
        for(int ix=x0;ix<=bounds.x1&&ix<640;ix+=step){
            const double i=ix+.5,j=iy+.5;
            if(x.pixel(i,j)<-1e-10||y.pixel(i,j)<-1e-10||z.pixel(i,j)<-1e-10)continue;
            const double inv=q.pixel(i,j);
            if(inv<=0)continue;
            const double w=1/inv;
            if(w<.1||w>farPlane)continue;
            const unsigned id=iy*640+ix;
            Ray &ray=grid[id];
            if(w>ray.z+1e-5*max(w,1.))continue;
            const double u=pu.pixel(i,j)*w,v=pv.pixel(i,j)*w;
            const V dx=(pu-q*u)*(w*s.width),dy=(pv-q*v)*(w*s.height);
            double mip=.5*log2(max(1e-20,max(dx.x*dx.x+dy.x*dy.x,dx.y*dx.y+dy.y*dy.y)));
            const double level=clamp(mip,0.,double(s.mips)-1.);
            if(!s.blend&&!map.visible(u,v,level))continue;
            if(!s.blend){ray.z=w;ray.hit[1]={};}
            const double desired=log2(w)-(s.flags&127)*(1./16);
            ray.hit[!!s.blend]={view,id,mesh,layer,s.texture,mode,float(w),float(mip),
                float(desired),float(fabs(n.y)/area),float(density),float(area),float(box),
                float(scale),float(u),float(v)};
        }
    }
}

static void draw(const float *m,unsigned at,const Place &p){
    FILE *f=geo[world];
    Mesh header;
    assert(fseek(f,at,SEEK_SET)==0&&fread(&header,sizeof(header),1,f)==1);
    assert(header.vertices&&header.vertices<65536&&header.skinned<=1&&header.passes<32768&&header.indices<1000000);
    unsigned bytes=sizeof header+header.vertices*mesh_stride(&header)+header.passes*72+((2*header.indices+3)&~3u);
    vector<uint32_t> storage(bytes/4);
    memcpy(storage.data(),&header,16);
    assert(fread(storage.data()+4,1,bytes-16,f)==bytes-16);
    auto *mesh=reinterpret_cast<Mesh*>(storage.data());
    layer_lod::install(mesh,world,layer_lod::geo_bytes[world],at,bytes);
    const auto *ix=mesh_indices(mesh);
    vector<Vertex> v(mesh->vertices);
    double scale=(p.kind&&p.scale>0)?p.scale:1,s=sin(p.yaw)*scale,c=cos(p.yaw)*scale;
    double lo[3]={},hi[3]={};
    for(unsigned i=0;i<mesh->vertices;i++){
        const auto &r=*packed_at(mesh,i);
        V a={r.p[0],r.p[1],r.p[2]};
        if(p.kind)a={c*a.x+s*a.z+p.pos[0],scale*a.y+p.pos[1],-s*a.x+c*a.z+p.pos[2]};
        for(int j=0;j<3;j++){
            double x=j==0?a.x:j==1?a.y:a.z;
            if(!i||x<lo[j])lo[j]=x;
            if(!i||x>hi[j])hi[j]=x;
        }
        auto proj=[&](unsigned j){return a.x*m[j]+a.y*m[4+j]+a.z*m[8+j]+m[12+j];};
        const double w=proj(3);
        v[i]={a,{320*(w+proj(0)),240*w-224*proj(1),w},0,0};
    }
    double box=m[15];
    for(unsigned i=0;i<3;i++)box+=max(lo[i]*m[4*i+3],hi[i]*m[4*i+3]);
    for(unsigned j=0;j<mesh->passes;j++){
        auto &pass=surfaces(mesh)[j];
        if(!pass.indices||!pass.bytes||!pass.mips||(pass.lod!=0&&pass.lod!=255))continue;
        assert(pass.indices%3==0&&pass.first+pass.indices<=mesh->indices);
        if(pass.mips>1)assert(pass.flags&128);
        if(pass.blend&&pass.blend!=4)continue;
        const auto *uv=pass.uv;
        Texture map{pass,{}};
        const unsigned off=at+unsigned(reinterpret_cast<const unsigned char*>(&pass)-reinterpret_cast<const unsigned char*>(mesh));
        for(unsigned i=pass.first;i<pass.first+pass.indices;i++){
            unsigned k=ix[i];assert(k<mesh->vertices);
            const auto &a=*packed_at(mesh,k);
            v[k].u=a.uv[0]*uv[0]+a.uv[1]*uv[2]+uv[4];
            v[k].v=a.uv[0]*uv[1]+a.uv[1]*uv[3]+uv[5];
            if((i-pass.first)%3==2)
                triangle(map,v[ix[i-2]],v[ix[i-1]],v[k],at,off,p.kind,scale,box);
        }
    }
}
int main(int argc,char **argv){
    assert(argc==6);
    step=atoi(argv[5]);
    assert(step>=1&&step<=16);
    FILE *in=fopen(argv[1],"rb"),*frames=fopen(argv[2],"rb");
    output=fopen(argv[3],"wb");
    assert(output&&in&&frames);
    unsigned count;
    for(view=0;fread(&count,4,1,in);view++){
        unsigned char b[22808];
        float m[16],fog;
        assert(fread(b,1,sizeof b,frames)==sizeof b);
        memcpy(&world,b+16,4);assert(world<7);
        memcpy(&fog,b+476,4);farPlane=fog;
        assert(farPlane>.1&&fread(m,4,16,in)==16);
        if(!geo[world]){
            const string name=string(argv[4])+"/w"+to_string(world);
            geo[world]=fopen((name+".geo").c_str(),"rb");
            tex[world]=fopen((name+".tex").c_str(),"rb");
            assert(geo[world]&&tex[world]&&fseek(geo[world],0,SEEK_END)==0);
            assert(unsigned(ftell(geo[world]))==layer_lod::geo_bytes[world]);
        }
        for(int y=step/2;y<480;y+=step)for(int x=step/2;x<640;x+=step)
            grid[y*640+x]=Ray{{},farPlane};
        for(unsigned i=0;i<count;i++){
            unsigned offset;Place pos;
            assert(fread(&offset,4,1,in)&&fread(&pos,sizeof pos,1,in));
            draw(m,offset,pos);
        }
        for(int y=step/2;y<480;y+=step)for(int x=step/2;x<640;x+=step)
            for(auto &hit:grid[y*640+x].hit)
                if(hit.layer&&((hit.mode>>8)&15)>1)assert(fwrite(&hit,sizeof hit,1,output));
    }
    assert(feof(in)&&fgetc(frames)==EOF&&!fclose(output));
    for(int i=0;i<7;i++)if(geo[i]){fclose(geo[i]);fclose(tex[i]);}
    assert(!fclose(frames)&&!fclose(in));
}
