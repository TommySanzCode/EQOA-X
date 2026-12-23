#pragma once
// Conservative rejection for the Xbox. Only an opaque triangle, or two
// triangles with an exactly shared edge, may cover an entire projected box.
// The PS2 scene/room rules still decide which objects can be considered.
#include "media.h"
#include <cmath>
namespace occlusion {
struct Projected {float x,y,z;};
struct Extent {float x0,y0,x1,y1,near_z;};
inline float positive_root(float a){
#if defined(XBOX) && defined(__SSE__)
    float out;
    __asm__("sqrtss %1,%0":"=x"(out):"x"(a));
    return out;
#else
    return std::sqrt(a);
#endif
}
inline float farther(float a,float b){return a>b?a:b;}
struct Edge {
    float x,y,c;
    bool set(Projected a,Projected b,Projected in,float margin=3.f){
        x=b.y-a.y;y=a.x-b.x;c=-x*a.x-y*a.y;
        float v=x*in.x+y*in.y+c;
        if(v<0){x=-x;y=-y;c=-c;v=-v;}
        // Inset each edge by three pixels for the difference between CPU
        // projection, GPU arithmetic, and pixel coverage at a silhouette.
        float guard=margin*positive_root(x*x+y*y);
        c-=guard;
        return v>guard;
    }
    bool inside(const Extent &box)const{
        return x*(x>=0?box.x0:box.x1)+y*(y>=0?box.y0:box.y1)+c>0;
    }
};
struct Cover {
    Edge sides[4];
    float far_z,area;
    unsigned n;
    bool hides(const Extent &box)const{
        if(box.near_z<=far_z+.125f)return false;
        for(unsigned j=0;j<n;j++)if(!sides[j].inside(box))return false;
        return true;
    }
};
// Assemble adjacent triangles only when two raw positions match exactly.
// The sides opposite the shared edge form a safe subset of the two faces.
struct Face {Projected q[3];const float *v[3];float area;};
inline bool solid(const Mesh *m,const Surface &s){
    return !s.layer&&!s.alpha&&!s.blend&&(s.lod==255||!s.lod)&&s.bytes&&
           s.first<=m->indices&&s.indices<=m->indices-s.first;
}
// Room meshes also contain mountains, floors, water and fine decoration.
// Keep only large opaque faces with substantial vertical area. Cache index
// offsets, never geometry pointers or projected coordinates. Partial lists
// only reduce the number of possible occluders.
struct WallList {
    static constexpr unsigned capacity=48;
    unsigned at,bytes,count;
    uint16_t index[capacity];
    void filter(const Mesh *m){
        const auto *ix=mesh_indices(m);
        count=0;
        for(unsigned j=0;j<m->passes;j++){
            const auto &s=surfaces(m)[j];
            if(!solid(m,s))continue;
            for(unsigned k=s.first;k+2<s.first+s.indices;k+=3){
                if(ix[k]>=m->vertices||ix[k+1]>=m->vertices||ix[k+2]>=m->vertices)continue;
                const float *a=packed_at(m,ix[k])->p,*b=packed_at(m,ix[k+1])->p,*c=packed_at(m,ix[k+2])->p;
                const float x=(b[0]-a[0])*(c[1]-a[1])-(c[0]-a[0])*(b[1]-a[1]);
                const float z=(b[2]-a[2])*(c[1]-a[1])-(c[2]-a[2])*(b[1]-a[1]);
                if(x*x+z*z<64.f*64.f)continue;
                index[count++]=uint16_t(k);
                if(count==capacity)return;
            }
        }
    }
};
struct WallCache {
    WallList entries[32][4];
    unsigned char next[32];
    unsigned scan,project;
    void reset(){
        for(auto &bucket:entries)for(auto &list:bucket)list.bytes=0;
        for(auto &n:next)n=0;
    }
    void begin(){scan=3*4096;project=512;}
    const WallList *find(const Mesh *m,unsigned at,unsigned bytes){
        if(!project||!m||!bytes||m->skinned||!m->passes||m->indices>65535)return nullptr;
        const unsigned key=((at>>2)*2654435761u)>>27;
        WallList *slot=nullptr;
        for(auto &list:entries[key]){
            if(list.bytes==bytes&&list.at==at){slot=&list;break;}
        }
        if(!slot){
            if(m->indices>scan)return nullptr;
            scan-=m->indices;
            slot=&entries[key][next[key]++&3];
            slot->at=at;slot->bytes=bytes;slot->filter(m);
        }
        if(!slot->count||slot->count>project)return nullptr;
        project-=slot->count;
        return slot;
    }
};
static_assert(sizeof(WallCache)<14*1024);
struct Map {
    static constexpr unsigned capacity=96;
    Cover masks[capacity];
    // Which of the existing masks can touch a screen cell? These bits
    // only prune the search. They never combine separate occluders.
    struct Cell {unsigned bits[capacity/32];};
    mutable Cell cells[12];
    mutable unsigned valid_cells;
    // Consecutive strip faces usually share two corners. Reuse only
    // projections made for this object, pose and camera.
    struct Corner { unsigned tag; Projected q; };
    Corner corners[256]{};
    unsigned serial=0;
    float proj[16];
    unsigned count,smallest;
    bool enabled;
    bool using_wall=false;
    float closest=1e9f;
    void reset(const float *m,bool use){
        enabled=use;using_wall=false;closest=1e9f;count=smallest=valid_cells=0;
        for(unsigned j=0;j<16;j++)proj[j]=m[j];
    }
    Projected project(float x,float y,float z)const{
        float w=x*proj[3]+y*proj[7]+z*proj[11]+proj[15];
        if(!(w>.25f))return {0,0,-1};
        float k=1.f/w;
        return {(x*proj[0]+y*proj[4]+z*proj[8]+proj[12])*320.f*k,
                (x*proj[1]+y*proj[5]+z*proj[9]+proj[13])*224.f*k,w};
    }
    const Cell &cell(float x,float y)const{
        // Four columns by three rows with a two-pixel overlap on each
        // side for projection rounding and the outermost scanout border.
        unsigned u=unsigned(int((x+320.f)*(1.f/160.f)));
        unsigned v=unsigned(int((y+240.f)*(1.f/160.f)));
        if(u>3)u=3;
        if(v>2)v=2;
        unsigned id=v*4+u;
        Cell &out=cells[id];
        if(!(valid_cells&(1u<<id))){
            const float left=float(u*160)-320.f,top=float(v*160)-240.f;
            // Reversing the endpoints makes Edge::inside use the maximum
            // dot product over the cell instead of the minimum. Failure
            // proves this mask cannot cover even one point of the cell.
            const Extent region{left+162,top+162,left-2,top-2,1e9f};
            for(auto &w:out.bits)w=0;
            for(unsigned k=0;k<count;k++)if(masks[k].hides(region))out.bits[k>>5]|=1u<<(k&31);
            valid_cells|=1u<<id;
        }
        return out;
    }
    bool hidden(const float *lo,const float *hi)const{
        if(!count)return false;
        // Reject early when even the nearest mask cannot cover the
        // entire box. The retained minimum may only become too small
        // after a replacement, which falls back to the full test.
        const float near_z=(proj[3]<0?hi[0]:lo[0])*proj[3]+(proj[7]<0?hi[1]:lo[1])*proj[7]+
                           (proj[11]<0?hi[2]:lo[2])*proj[11]+proj[15];
        if(near_z<=closest+.125f)return false;
        Extent box;
        return bounds(lo,hi,box)&&hidden(box);
    }
    bool bounds(const float *lo,const float *hi,Extent &box)const{
        box={1e9f,1e9f,-1e9f,-1e9f,1e9f};
        for(unsigned k=0;k<8;k++){
            Projected p=project(k&1?hi[0]:lo[0],k&2?hi[1]:lo[1],k&4?hi[2]:lo[2]);
            if(!(p.z>1))return false;
            if(p.x<box.x0)box.x0=p.x;
            if(p.x>box.x1)box.x1=p.x;
            if(p.y<box.y0)box.y0=p.y;
            if(p.y>box.y1)box.y1=p.y;
            if(p.z<box.near_z)box.near_z=p.z;
        }
        // Cover all of the 480-line scanout, including both borders.
        if(box.x0<-321)box.x0=-321;
        if(box.x1>321)box.x1=321;
        if(box.y0<-241)box.y0=-241;
        if(box.y1>241)box.y1=241;
        return box.x0<=box.x1&&box.y0<=box.y1;
    }
    bool hidden(const Extent &box)const{
        if(count<12){
            for(unsigned k=0;k<count;k++)if(masks[k].hides(box))return true;
            return false;
        }
        // A mask hiding the entire box must touch both opposite corners.
        // Visit the survivors in original order and repeat the exact test.
        const auto &a=cell(box.x0,box.y0),&b=cell(box.x1,box.y1);
        for(unsigned i=0;i<capacity/32;i++){
            unsigned bits=a.bits[i]&b.bits[i];
            while(bits){
                unsigned k=32*i+__builtin_ctz(bits);
                if(masks[k].hides(box))return true;
                bits&=bits-1;
            }
        }
        return false;
    }
    void keep(Cover c){
        // The near neighbourhood supplies blockers for floor contacts,
        // shadows and aiming. New room masks affect distant draws only.
        if(using_wall&&c.far_z<66.f)c.far_z=66.f;
        if(c.far_z<closest)closest=c.far_z;
        valid_cells=0;
        if(count<capacity){
            masks[count]=c;
            if(c.area<masks[smallest].area)smallest=count;
            ++count;
        }else if(c.area>masks[smallest].area){
            masks[smallest]=c;
            for(unsigned k=0;k<count;k++)if(masks[k].area<masks[smallest].area)smallest=k;
        }
    }
    static float side(Projected a,Projected b,Projected c){
        return (b.x-a.x)*(c.y-a.y)-(b.y-a.y)*(c.x-a.x);
    }
    static bool same(const float *a,const float *b){
        return a==b||(a[0]==b[0]&&a[1]==b[1]&&a[2]==b[2]);
    }
    void join(const Face &f,const Face &g,float margin=3.f){
        if(f.area<256||g.area<256)return;
        for(unsigned i=0;i<3;i++)for(unsigned j=0;j<3;j++){
            if(!same(f.v[i],g.v[j]))continue;
            int b=(i+1)%3,c=(i+2)%3,u=(j+1)%3,v=(j+2)%3;
            if(!same(f.v[b],g.v[u])&&!same(f.v[b],g.v[v]))continue;
            Projected a0=f.q[i],b0=f.q[b],c0=f.q[c],d0=g.q[same(f.v[b],g.v[u])?v:u];
            if(!(side(a0,b0,c0)*side(a0,b0,d0)<0))return;
            Cover oc;
            oc.n=4;oc.area=f.area+g.area;
            if(count==capacity&&oc.area<=masks[smallest].area)return;
            oc.far_z=farther(farther(a0.z,b0.z),farther(c0.z,d0.z));
            if(oc.sides[0].set(a0,c0,b0,margin)&&oc.sides[1].set(b0,c0,a0,margin)&&
               oc.sides[2].set(a0,d0,b0,margin)&&oc.sides[3].set(b0,d0,a0,margin))keep(oc);
            return;
        }
    }
    // A large wall can reach past the eye while the other triangle of its
    // strip still fills the view. Retain only a smaller triangle INSIDE the
    // crossing one. Its two front endpoints must match the previous face.
    // The synthetic third point is never submitted or used by another face.
    void join_partial(const Place &p,float sine,float cosine,float scale,
                      const Face &prev,Face f){
        if(prev.area<4096.f)return;
        unsigned bad=f.q[0].z<1?0:f.q[1].z<1?1:2;
        unsigned a=(bad+1)%3,b=(bad+2)%3;
        if(f.q[a].z<2.f||f.q[b].z<2.f)return;
        const auto shared=[&](unsigned i){
            return same(f.v[i],prev.v[0])||same(f.v[i],prev.v[1])||same(f.v[i],prev.v[2]);
        };
        if(!shared(a)||!shared(b))return;
        // Use the farther endpoint so that the retained edge stays long.
        unsigned good=f.q[a].z>f.q[b].z?a:b;
        float end=f.q[good].z;
        if(end<4.f)return;
        const float *v=f.v[bad];
        float x=p.pos[0]+cosine*v[0]+sine*v[2],y=p.pos[1]+v[1]*scale,
              z=p.pos[2]-sine*v[0]+cosine*v[2];
        float start=x*proj[3]+y*proj[7]+z*proj[11]+proj[15];
        const float t=(2.f-start)/(end-start);
        if(!(t>0.f&&t<.8f))return;
        float point[3];
        for(unsigned j=0;j<3;j++)point[j]=v[j]+t*(f.v[good][j]-v[j]);
        f.v[bad]=point;
        f.q[bad]=project(p.pos[0]+cosine*point[0]+sine*point[2],p.pos[1]+point[1]*scale,
                         p.pos[2]-sine*point[0]+cosine*point[2]);
        if(!(f.q[bad].z>1.9f&&f.q[bad].z<2.1f))return;
        f.area=side(f.q[0],f.q[1],f.q[2]);
        if(f.area>4096.f)join(f,prev,6.f);
    }
    void add(const Place &p,const Mesh *m,float sine,float cosine,const WallList *walls=nullptr){
        if(!enabled||!m||m->skinned||!m->passes)return;
        using_wall=walls!=nullptr;
        float scale=p.scale>0?p.scale:1;
        // Only 16 bits are needed for the index. On serial wrap,
        // invalidate tags before a previous object can match again.
        if(serial==65535){
            for(auto &corner:corners)corner.tag=0;
            serial=0;
        }
        unsigned generation=++serial<<16;
        const auto *ix=mesh_indices(m);
        const unsigned groups=walls?1:m->passes;
        for(unsigned j=0;j<groups;j++){
            const auto &s=surfaces(m)[j];
            if(!walls&&!solid(m,s))continue;
            Face prev{};
            const unsigned n=walls?walls->count:s.indices/3;
            for(unsigned t=0;t<n;t++){
                const unsigned k=walls?walls->index[t]:s.first+3*t;
                Face f;
                if(ix[k]>=m->vertices||ix[k+1]>=m->vertices||ix[k+2]>=m->vertices)continue;
                for(unsigned i=0;i<3;i++){
                    unsigned id=ix[k+i];
                    const float *v=packed_at(m,id)->p;
                    f.v[i]=v;
                    Corner &corner=corners[id&255];
                    if(corner.tag!=(generation|id)){
                        corner.tag=generation|id;
                        corner.q=project(p.pos[0]+cosine*v[0]+sine*v[2],p.pos[1]+v[1]*scale,
                                         p.pos[2]-sine*v[0]+cosine*v[2]);
                    }
                    f.q[i]=corner.q;
                }
                auto a=f.q[0],b=f.q[1],c=f.q[2];
                if(a.z<1||b.z<1||c.z<1){
                    if(prev.area>=4096.f)join_partial(p,sine,cosine,scale,prev,f);
                    continue;
                }
                if((a.x<-320&&b.x<-320&&c.x<-320)||(a.x>320&&b.x>320&&c.x>320)||
                   (a.y<-240&&b.y<-240&&c.y<-240)||(a.y>240&&b.y>240&&c.y>240))continue;
                // project() uses positive Y up, before the viewport inversion.
                f.area=side(a,b,c);
                if(f.area<256)continue;
                join(f,prev);prev=f;
                Cover oc{};
                if(count==capacity&&f.area<=masks[smallest].area)continue;
                oc.n=3;oc.area=f.area;oc.far_z=farther(a.z,farther(b.z,c.z));
                if(oc.sides[0].set(a,b,c)&&oc.sides[1].set(b,c,a)&&oc.sides[2].set(c,a,b))keep(oc);
            }
        }
    }
};
}
