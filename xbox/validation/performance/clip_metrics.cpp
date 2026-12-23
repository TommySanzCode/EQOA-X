// Measure triangle and material coverage of actual, pre-queue submissions.
#include <cmath>
#include <cstdlib>
#include <cstdint>
#include <cstdio>
#include <cassert>
#include <map>
#include <vector>
#include <algorithm>
#include "media.h"
#include "clip_sides.h"
struct Record {unsigned at,size;uint64_t skip;Place p;};
static_assert(sizeof(Record)==88);
struct Cost{
    int models,verts,passes,tri,near,side,whole,whole_tri,box,box_tri;
};
int main(int argc,char **argv){
    assert(argc==4);
    float limit=std::strtof(argv[3],nullptr);
    uint64_t runs=0,removed=0;
    auto in=fopen(argv[1],"rb"),geo=fopen(argv[2],"rb");
    assert(in&&geo);
    std::map<unsigned,std::vector<char>> bank;
    float v[51];
    auto m=v+35;
    static float pts[65536][3];
    static unsigned mask[65536],reference[65536];
    Cost total[2]{};
    unsigned n,frames=0;
    while(fread(&n,4,1,in)){
        ++frames;
        assert(fread(v,sizeof v,1,in));
        ClipSides sides;set_clip_sides(&sides,m);
        while(n--){
            Record r;
            assert(fread(&r,sizeof r,1,in));
            auto &p=r.p;
            auto &data=bank[r.at];
            if(data.empty()){
                data.resize(r.size);
                assert(!fseek(geo,r.at,SEEK_SET)&&fread(data.data(),r.size,1,geo));
            }
            auto s=reinterpret_cast<const Mesh*>(data.data());
            const auto *ix=mesh_indices(s);
            float scale=p.scale>0?p.scale:1,c=cosf(p.yaw)*scale,sn=sinf(p.yaw)*scale;
            bool cross=false;
            for(unsigned i=0;i<s->vertices;i++){
                auto u=packed_at(s,i)->p;
                auto q=pts[i];q[0]=p.pos[0]+u[0]*c+u[2]*sn;q[1]=p.pos[1]+u[1]*scale;q[2]=p.pos[2]-u[0]*sn+u[2]*c;
                auto f=[&](int k){return q[0]*m[k]+q[1]*m[k+4]+q[2]*m[k+8]+m[k+12];};
                float x=f(0),y=f(1),z=f(3);
                mask[i]=clip_sides(&sides,q)|(z<.1f?16:0);
                // Independent double-precision view then projection. The
                // reference includes the two 16-line overscan margins.
                double eye[4]={},out[4]={};
                for(int j=0;j<4;j++)for(int k=0;k<4;k++)
                    eye[j]+=(k==3?1.:q[k])*v[3+4*k+j];
                for(int j=0;j<4;j++)for(int k=0;k<4;k++)
                    out[j]+=eye[k]*v[19+4*k+j];
                // Check the same linear half-space on both sides of the
                // eye, without its .25 offset. At all positive depths this
                // frustum encloses the physical 640x480 target. Testing
                // just the original side on a behind-eye endpoint would
                // reverse the meaning of a wider field of view.
                const double d=out[3],w=d*1.016,h=d*1.09;
                reference[i]=(out[0]<-w?1:0)|(out[0]>w?2:0)|(out[1]<-h?4:0)|(out[1]>h?8:0);
                if(limit>0&&d>limit)reference[i]|=32;
                if(limit>0&&z>limit+2.f)mask[i]|=32;
                assert(!(mask[i]&47&~reference[i]));
                cross|=z<.1f;
            }
            auto &cost=total[cross];
            cost.models++;cost.verts+=s->vertices;
            for(unsigned i=0;i<s->passes;i++){
                const auto &surf=surfaces(s)[i];
                if(!surf.indices)continue;
                for(unsigned start=0;start<surf.indices;start+=96){
                    const unsigned stop=std::min<unsigned>(start+96,surf.indices);
                    PassBox part={{1e8f,1e8f,1e8f},{-1e8f,-1e8f,-1e8f}};
                    unsigned common=47;
                    for(unsigned q=start;q<stop;q++){
                        unsigned k=ix[surf.first+q];
                        common&=reference[k];
                        for(unsigned axis=0;axis<3;axis++){
                            part.low[axis]=std::min(part.low[axis],pts[k][axis]);
                            part.high[axis]=std::max(part.high[axis],pts[k][axis]);
                        }
                    }
                    ++runs;
                    if(run_outside(&sides,&part,v+3,limit)){
                        ++removed;
                        assert(common);
                    }
                }
                if(surf.blend)continue;
                ++cost.passes;
                unsigned common=31,shared_plane=15;
                float low[3]={1e8f,1e8f,1e8f},high[3]={-1e8f,-1e8f,-1e8f};
                for(unsigned j=surf.first;j<surf.first+surf.indices;j+=3){
                    unsigned shared=mask[ix[j]]&mask[ix[j+1]]&mask[ix[j+2]];
                    common&=shared;
                    shared_plane&=reference[ix[j]]&reference[ix[j+1]]&reference[ix[j+2]];
                    cost.tri++;if(shared&16)cost.near++;else if(shared)cost.side++;
                    for(unsigned k=j;k<j+3;k++)for(int a=0;a<3;a++){
                        low[a]=std::min(low[a],pts[ix[k]][a]);high[a]=std::max(high[a],pts[ix[k]][a]);
                    }
                }
                if(common){cost.whole++;cost.whole_tri+=surf.indices/3;}
                PassBox box={{low[0],low[1],low[2]},{high[0],high[1],high[2]}};
                if(pass_outside(&sides,&box)){
                    assert(shared_plane);
                    if(s->vertices>=96&&s->passes>1){
                        cost.box++;cost.box_tri+=surf.indices/3;
                    }
                }
            }
        }
    }
    printf("%u frames, %llu runs, %llu outside\n",frames,(unsigned long long)runs,(unsigned long long)removed);
    for(auto &t:total)
        printf("%d meshes %d vertices %d passes %d triangles, %d behind, %d offside. %d whole passes %d triangles. %d rejected boxes %d triangles.\n",t.models,t.verts,t.passes,t.tri,t.near,t.side,t.whole,t.whole_tri,t.box,t.box_tri);
}
