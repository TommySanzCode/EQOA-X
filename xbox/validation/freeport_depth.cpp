// CPU visibility oracle. It uses actual placement, triangle and material data
// from both submissions, without room flags or any portal code. Compare the
// closest opaque surface in the originals and the first depth of any omitted
// triangle, including cutouts and blends. The CPU approximation excludes deferred passes.
#include <cstdio>
#include <cstdlib>
#include <cstdint>
#include <cstring>
#include <cassert>
#include <algorithm>
#include <cmath>
#include <vector>
#include <map>
#include "media.h"
constexpr unsigned W=640,H=480;
float keep[H][W],cut[H][W];
unsigned ids[H][W],owners[H][W];
struct V {float x,y,w;};
struct Record {unsigned at,size;uint64_t skip;Place p;};
static_assert(sizeof(Record)==88);
std::map<unsigned,std::vector<unsigned char>> meshes;
FILE *geo;
bool match(const Record &r,const std::vector<Record> &trace){
    for(const Record &s:trace)if(r.at==s.at&&!memcmp(&r,&s,sizeof r))return true;
    return false;
}
void raster(V a,V b,V c,bool omit,unsigned id){
    float dx=b.x-a.x,dy=b.y-a.y,bx=c.x-a.x,by=c.y-a.y;
    float area=dx*by-dy*bx;
    if(area<=0.00001f)return;
    const int x0=std::max(0,(int)std::ceil(std::min({a.x,b.x,c.x})));
    const int x1=std::min(W-1,(unsigned)std::max(0.f,std::max({a.x,b.x,c.x})));
    const int y0=std::max(0,(int)std::ceil(std::min({a.y,b.y,c.y})));
    const int y1=std::min(H-1,(unsigned)std::max(0.f,std::max({a.y,b.y,c.y})));
    auto dest=omit?cut:keep;
    float wa=(b.w-a.w)/area,wb=(c.w-a.w)/area;
    for(int y=y0;y<=y1;y++)for(int x=x0;x<=x1;x++){
        float s=(x-a.x)*by-(y-a.y)*bx,t=(y-a.y)*dx-(x-a.x)*dy;
        if(s<0||t<0||s+t>area)continue;
        float depth=a.w+s*wa+t*wb;
        if(depth>dest[y][x]){
            dest[y][x]=depth;
            if(omit)ids[y][x]=id;else owners[y][x]=id;
        }
    }
}
void triangle(const V *vs,unsigned i,unsigned j,unsigned k,bool omit,unsigned id){
    constexpr float near=.1f;
    V a[3]={vs[i],vs[j],vs[k]},p[4];
    int n=0;
    for(unsigned l=0;l<3;l++){
        V u=a[l],v=a[(l+1)%3];
        if(u.w>=near)p[n++]=u;
        if((u.w>=near)!=(v.w>=near)){
            float f=(near-u.w)/(v.w-u.w);
            p[n++]={u.x+f*(v.x-u.x),u.y+f*(v.y-u.y),near};
        }
    }
    for(int l=0;l<n;l++){
        V &v=p[l];v.w=1.f/v.w;
        v.x=(W*.5f-.5f)+v.x*v.w*W*.5f;
        v.y=(H*.5f-.5f)+v.y*v.w*H*(224.f/480.f);
    }
    for(int l=2;l<n;l++)raster(p[0],p[l-1],p[l],omit,id);
}
static unsigned long long rejected,indices,all;
void draw(const Record &r,const float *m,bool omit){
    const auto &p=r.p;
    if(omit){rejected++;assert(p.kind==1);}
    auto &data=meshes[r.at];
    if(data.empty()){
        data.resize(r.size);assert(!fseek(geo,r.at,SEEK_SET));assert(fread(data.data(),r.size,1,geo)==1);
    }
    auto mesh=(const Mesh*)data.data();
    assert(r.size==data.size()&&!mesh->skinned);
    auto ix=mesh_indices(mesh);
    float scale=p.scale>0?p.scale:1,s=std::sin(p.yaw)*scale,c=std::cos(p.yaw)*scale;
    static V verts[65536];
    for(unsigned j=0;j<mesh->vertices;j++){
        auto v=packed_at(mesh,j)->p;
        float x=p.pos[0]+v[0]*c+v[2]*s,y=p.pos[1]+v[1]*scale,z=p.pos[2]-v[0]*s+v[2]*c;
        auto q=[&](unsigned b){return x*m[b]+y*m[b+4]+z*m[b+8]+m[b+12];};
        verts[j]={q(0),q(1),q(3)};
    }
    for(unsigned j=0;j<mesh->passes;j++){
        if(j<64&&(r.skip>>j&1))continue;
        auto &s=surfaces(mesh)[j];all+=s.indices;
        if(omit)indices+=s.indices;
        else if(s.alpha||s.blend||s.layer)continue;
        for(unsigned k=s.first;k+2<s.first+s.indices;k+=3)
            triangle(verts,ix[k],ix[k+1],ix[k+2],omit,r.at);
    }
}
int main(int argc,char **argv){
    assert(argc==4);
    auto a=fopen(argv[1],"rb"),b=fopen(argv[2],"rb");geo=fopen(argv[3],"rb");
    assert(a&&b&&geo);
    unsigned long long differences=0,delta=0,covered=0,count=0;
    unsigned frame=0,bad=0;
    while(true){
        unsigned n,r;
        if(!fread(&n,4,1,a))break;
        float view[51],copy[51];assert(fread(view,4,51,a)==51);
        assert(fread(&r,4,1,b)==1&&fread(copy,4,51,b)==51&&!memcmp(view,copy,sizeof view));
        std::vector<Record> prev(n),now(r);
        assert(fread(prev.data(),88,n,a)==n&&fread(now.data(),88,r,b)==r);
        memset(keep,0,sizeof keep);memset(cut,0,sizeof cut);
        count+=n;
        for(auto &item:prev)draw(item,view+35,!match(item,now));
        for(auto &item:now)if(!match(item,prev))delta++;
        int changes=0;
        for(unsigned y=0;y<H;y++)for(unsigned x=0;x<W;x++)if(cut[y][x]>0){
            covered++;
            if(cut[y][x]>keep[y][x]){
                if(!changes&&bad<8)printf("%u %d %d: missing %u z=%.2f versus %.2f (%u)\n",frame,x,y,ids[y][x],1/cut[y][x],keep[y][x]>0?1/keep[y][x]:-1.f,owners[y][x]);
                changes++;differences++;
            }
        }
        if(changes)bad++;
        frame++;
    }
    assert(frame==500&&feof(a)&&fgetc(b)==EOF);
    assert(covered>0&&rejected>delta);
    printf("Frames %u, baseline %llu draws %llu indices, omitted %llu draws %llu indices, additional %llu draws, omitted depth %llu samples, closer %llu samples over %u frames\n",frame,count,all,rejected,indices,delta,covered,differences,bad);
    return differences!=0;
}
