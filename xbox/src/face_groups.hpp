#pragma once
#include "media.h"
#include <cmath>

// Consecutive triangles in a disc mesh tend to share the same room or
// terrain cell. Keep only their local bounds across frames. Never retain
// a mesh pointer into the streaming ring, or change triangle order.
namespace face_groups {
constexpr unsigned stride=48; // 16 triangles
struct Bounds {
    float lo[3],hi[3];
    bool touches(const float *a,const float *b)const{
        return !(lo[0]>b[0]||hi[0]<a[0]||lo[2]>b[2]||hi[2]<a[2]||lo[1]>b[1]||hi[1]<a[1]);
    }
};
struct Cache {
    static constexpr unsigned capacity=1536,slots=48;
    Bounds group[capacity];
    struct Entry {unsigned key,bytes,first,end;};
    Entry items[slots];
    unsigned next,cursor;

    void reset(){
        cursor=next=0;
        for(auto &e:items)e.end=0;
    }
    const Bounds *find(const Mesh *m,unsigned key,unsigned bytes){
        if(!m||m->skinned||m->indices<stride*3||m->indices>capacity*stride/3)return nullptr;
        for(const auto &e:items)if(e.end&&e.key==key&&e.bytes==bytes)return group+e.first;
        const unsigned count=(m->indices+stride-1)/stride;
        if(cursor+count>capacity)cursor=0;
        for(auto &e:items)if(cursor<e.end&&cursor+count>e.first)e.end=0;
        const uint16_t *ix=mesh_indices(m);
        for(unsigned i=0;i<count;i++){
            auto &b=group[cursor+i];
            for(int j=0;j<3;j++){b.lo[j]=1e30f;b.hi[j]=-1e30f;}
            bool valid=true;
            for(unsigned k=i*stride;k<m->indices&&k<(i+1)*stride;k++){
                if(ix[k]>=m->vertices)continue;
                const float *p=packed_at(m,ix[k])->p;
                for(int j=0;j<3;j++){
                    if(!(fabsf(p[j])<1e6f))valid=false;
                    if(p[j]<b.lo[j])b.lo[j]=p[j];
                    if(p[j]>b.hi[j])b.hi[j]=p[j];
                }
            }
            // Cover the ray's barycentric tolerance and rounding during
            // local projection. A malformed group always takes the slow path.
            for(int j=0;j<3;j++){
                if(!valid||b.lo[j]>b.hi[j]){b.lo[j]=-1e30f;b.hi[j]=1e30f;continue;}
                float pad=.015625f+.00004f*(b.hi[j]-b.lo[j]);
                b.lo[j]-=pad;b.hi[j]+=pad;
            }
        }
        items[next]={key,bytes,cursor,cursor+count};
        next=(next+1)%slots;
        cursor+=count;
        return group+cursor-count;
    }
};
// Callers validate the surface extent first. Unaligned surface ranges
// take the original path in case a triangle crosses a group boundary.
template<class Touch,class Face> inline bool visit(const Surface &s,const Bounds *groups,Touch touches,Face face){
    unsigned end=s.first+s.indices;
    if(!groups||s.first%3){
        for(unsigned t=s.first;t+2<end;t+=3)if(face(t))return true;
        return false;
    }
    unsigned i=s.first/stride;
    for(unsigned first=s.first;first+2<end;i++){
        unsigned limit=(i+1)*stride;
        if(limit>end)limit=end;
        if(touches(groups[i]))for(unsigned t=first;t+2<limit;t+=3)if(face(t))return true;
        first=limit;
    }
    return false;
}
}
