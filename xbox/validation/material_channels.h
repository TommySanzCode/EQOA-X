#pragma once
#include <stdint.h>

// Each entry is the single-precision result of dividing the original
// channel by 255. Multiplying by a rounded reciprocal instead would change
// some values by one ULP. Keep the shader constants and multiply order.
#define CHANNEL4(i) (i)/255.f, ((i)+1)/255.f, ((i)+2)/255.f, ((i)+3)/255.f
#define CHANNEL16(i) CHANNEL4(i), CHANNEL4((i)+4), CHANNEL4((i)+8), CHANNEL4((i)+12)
static const float material_channel[256]={
    CHANNEL16(0),CHANNEL16(16),CHANNEL16(32),CHANNEL16(48),
    CHANNEL16(64),CHANNEL16(80),CHANNEL16(96),CHANNEL16(112),
    CHANNEL16(128),CHANNEL16(144),CHANNEL16(160),CHANNEL16(176),
    CHANNEL16(192),CHANNEL16(208),CHANNEL16(224),CHANNEL16(240)
};
#undef CHANNEL16
#undef CHANNEL4
static inline void material_color(float *out,const uint8_t *base,const uint8_t *emission,
                                  const uint8_t *modulation,unsigned tint){
    // Placement colors on the world have already contributed to lighting.
    // Preserve the RGBA to ARGB mapping, with alpha in the high tint byte.
    if(!modulation&&tint==0xffffffffu){
        for(unsigned i=0;i<4;i++)out[i]=material_channel[base[i]];
    }else for(unsigned i=0;i<4;i++){
        unsigned c=(tint>>(8*(i==3?3:2-i)))&255;
        float m=modulation?material_channel[modulation[i]]:1.f;
        out[i]=material_channel[base[i]]*m*material_channel[c];
    }
    for(unsigned i=0;i<3;i++)out[12+i]=material_channel[emission[i]];
}
