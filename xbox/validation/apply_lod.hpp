#pragma once
// Decode at a cache fill, never per frame. The on-disc bytes stay intact.
// Only the matching geometry layout is supported. All original raw layer
// flags in this export are zero. Bit 7 distinguishes a verified magnitude
// from an ordinary surface, synthetic effect, UI or unrecognized mapping.
#include <stdint.h>
namespace layer_lod {
#include "lod_data.hpp"
static constexpr unsigned count = sizeof(geo_bytes)/sizeof(*geo_bytes);
static inline void install(Mesh *mesh,unsigned world,unsigned bytes,unsigned at,unsigned length){
    if(world>=count||bytes!=geo_bytes[world]||at>bytes||length>bytes-at||at%4)return;
    if(!mesh||length<sizeof(Mesh)||!mesh->vertices||mesh->vertices>65535||mesh->skinned>1||
       mesh->vertices>(length-sizeof(Mesh))/mesh_stride(mesh))return;
    const unsigned first=sizeof(Mesh)+mesh->vertices*mesh_stride(mesh);
    if(mesh->passes>(length-first)/sizeof(Surface))return;
    const Surface *s=surfaces(mesh);
    unsigned pos=at+first;
    for(unsigned j=0;j<mesh->passes;j++,pos+=sizeof(Surface)){
        if(!s[j].bytes||!s[j].indices||s[j].mips<2||s[j].flags)continue;
        const unsigned off=(pos>>2)&65535u;
        const unsigned page=first_page[world]+(pos>>18);
        unsigned i=first_entry[page],end=first_entry[page+1],high=end;
        while(i<high){
            unsigned mid=i+(high-i)/2;
            if(words[mid]<off)i=mid+1;
            else high=mid;
        }
        unsigned k;
        if(i<end&&words[i]==off)k=magnitudes[i];
        else if(s[j].blend==4)k=(j&&s[j-1].wrap==3)?57:53;
        else k=s[j].wrap==3?127:101;
        const_cast<Surface*>(s)[j].flags=uint8_t(128|k);
    }
}
}
