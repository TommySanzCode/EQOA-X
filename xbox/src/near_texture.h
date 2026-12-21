#pragma once
#include <stdint.h>
#include "near_texture_ids.h"

// Limit the correction to the ordinary opaque base passes for which every
// matching source layer produced TEX1_1 K=-101. No cutout/tree edges, blends,
// moving UVs, alternate layers, one-level materials or unrecognized flags.
static inline int near_texture_eligible(const Surface *s){
    if(!s->bytes||!s->indices||s->mips<2||s->alpha||s->blend||s->wrap||s->layer||
       s->flags||s->scroll[0]!=0||s->scroll[1]!=0)return 0;
    unsigned lo=0,hi=sizeof near_texture_ids/sizeof *near_texture_ids;
    while(lo<hi){
        unsigned mid=(lo+hi)/2;
        if(near_texture_ids[mid]<s->texture)lo=mid+1;
        else if(near_texture_ids[mid]>s->texture)hi=mid;
        else return 1;
    }
    return 0;
}

// The original requested base level through positive view Z = 2^(101/16).
// Only correct while the entire object lies inside that interval. Fade over
// its outer half, keep all mip levels and limit the change to two levels.
// Values are magnitudes in 1/32 level increments. Include a rounding margin.
static inline unsigned near_texture_steps(float far_z){
    float amount=(1.f-(far_z+.0625f)*(1.f/79.4788999727f))*128.f;
    if(!(amount>0)||!(far_z>0))return 0;
    return amount>=64.f?64u:(unsigned)amount;
}
static inline const Surface *near_texture_pass(const Surface *s,unsigned pass,unsigned mask,
                                               unsigned steps,Surface *copy){
    if(!steps||pass>=32||!(mask&(1u<<pass)))return s;
    *copy=*s;
    // Local copy only. The underlying packed file and mesh never change.
    copy->flags=(uint8_t)(128u|steps);
    return copy;
}
// Posed characters use the same conservative fade as scenery. All ordinary
// opaque base passes admitted by the media audit have TEX1 K = -101.
// Replacements may change the palette or texture, never the source layer.
static inline int actor_opaque_layer(const Surface *s){
    return s->bytes&&s->indices&&s->mips>1&&!s->alpha&&!s->blend&&!s->wrap&&
           !s->layer&&s->scroll[0]==0&&s->scroll[1]==0;
}
static inline const Surface *actor_texture_pass(const Surface *original,const Surface *pass,
                                               unsigned trim,unsigned steps,Surface *copy){
    if(!steps||steps>64||trim||original->flags||!actor_opaque_layer(original)||
       !pass->bytes||pass->mips<2||pass->alpha)return pass;
    if(pass!=copy)*copy=*pass;
    // Only this temporary pass can have 65..128. Keep world markers separate.
    copy->flags=(uint8_t)(64u+steps);
    return copy;
}
static inline unsigned texture_filter(unsigned kind,const Surface *s,unsigned levels){
    if(levels<2)return 0x02022000u;
    // Kelvin's signed 13-bit bias is in 1/256 levels. Preserve the nonzero
    // convolution selector in bits 13..15, minification and magnification.
    unsigned amount=(kind==MEDIA_WORLD&&s->flags>128&&s->flags<=192)?s->flags-128u:0;
    if(kind==MEDIA_ACTOR&&s->flags>64&&s->flags<=128&&actor_opaque_layer(s))amount=s->flags-64u;
    return 0x02062000u|((0u-amount*8u)&0x1fffu);
}
