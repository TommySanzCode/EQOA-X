#pragma once
#include "media.h"
#include <cstring>
// PS2 strips can repeat entire vertices at strip boundaries. Only remap
// references when every byte agrees, including the normal, UV, lighting,
// weights and bones. The order of triangles and the original files stay
// unchanged. Hash collisions can only cost a missed opportunity to share.
namespace mesh_cache {
inline void share(Mesh *m){
    constexpr unsigned limit=8192,mask=8191;
    if(m->vertices<12||m->vertices>limit)return;
    static uint16_t table[mask+1],canonical[limit];
    std::memset(table,0,sizeof table);
    const unsigned bytes=mesh_stride(m);
    for(unsigned i=0;i<m->vertices;i++){
        const PackedVertex *p=packed_at(m,i);
        uint32_t x,y,z;
        std::memcpy(&x,p->p,4);
        std::memcpy(&y,p->p+1,4);
        std::memcpy(&z,p->p+2,4);
        unsigned bucket=((x*2654435761u)^(y*2246822519u)^(z*3266489917u))>>19;
        canonical[i]=i;
        for(unsigned n=0;n<8;n++,bucket=(bucket+1)&mask){
            unsigned prev=table[bucket];
            if(!prev){table[bucket]=i+1;break;}
            if(!std::memcmp(p,packed_at(m,prev-1),bytes)){
                canonical[i]=prev-1;break;
            }
        }
    }
    auto *indices=const_cast<uint16_t*>(mesh_indices(m));
    for(unsigned i=0;i<m->indices;i++)
        if(indices[i]<m->vertices)indices[i]=canonical[indices[i]];
}
}
