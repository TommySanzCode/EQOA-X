#pragma once
#include <stdint.h>
#include <string.h>

// A complete lit object owns a unique version and an immutable vertex
// count. Cache its exact starting index in each bank. Two versions may
// hash to the same slot, but a collision can only force another upload.
// Tags refer only to last frame. Bank wraps invalidate both sets of tags.
#define SCENERY_PACKED 1
typedef struct {
    uint32_t tag[2][2][512];
    uint16_t at[2][2][512];
    uint32_t serial;
    unsigned current;
} SceneryPages;
static inline void pages_begin(SceneryPages *p){
    p->current^=1;
    memset(p->tag[p->current],0,sizeof p->tag[0]);
}
static inline void pages_wrap(SceneryPages *p,unsigned bank){
    for(unsigned i=0;i<2;i++)memset(p->tag[i][bank],0,sizeof p->tag[0][0]);
}
// Use a new version on every relight, including a new or recycled object.
// On exhaustion, remain on the full-copy path for the rest of this session.
static inline uint32_t pages_new(SceneryPages *p){
    if(p->serial!=UINT32_MAX)++p->serial;
    return p->serial;
}
static inline unsigned pages_previous(const SceneryPages *p,unsigned bank,uint32_t version){
    unsigned i=version&511u,prev=p->current^1;
    return p->tag[prev][bank][i]==version?p->at[prev][bank][i]:0;
}
static inline int pages_match(SceneryPages *p,unsigned bank,unsigned first,uint32_t version){
    // Four full HUD vertices occupy the first 144 bytes, rounded up to
    // five 32-byte positions. All later writes in the bank move forward.
    if(first<5||first>=65536u||!version||version==UINT32_MAX)return 0;
    unsigned i=version&511u;
    p->tag[p->current][bank][i]=version;
    p->at[p->current][bank][i]=(uint16_t)first;
    return pages_previous(p,bank,version)==first;
}
