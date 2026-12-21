// Independent scalar oracle. Force actual divisions and strict ordering.
// Include every channel triple (texture, modulation, tint) in the first slot.
// The other slots exercise different ARGB positions and all alpha values.
#include <assert.h>
#include <stdio.h>
#include <stdint.h>
#include <string.h>
#include <material_channels.h>

static volatile float max_channel=255.f;
static float unit(unsigned x){return x/max_channel;}
static unsigned checks,reciprocal_changes;
static void validate(const uint8_t base[4],const uint8_t *paint,const uint8_t emission[4],uint32_t tint){
    float actual[16],expected[16];
    for(unsigned i=0;i<16;i++)actual[i]=expected[i]=(float)(2+i);
    material_color(actual,base,emission,paint,tint);
    uint8_t component[4]={(uint8_t)(tint>>16),(uint8_t)(tint>>8),(uint8_t)tint,(uint8_t)(tint>>24)};
    for(unsigned i=0;i<4;i++){
        float m=paint?unit(paint[i]):1.f;
        expected[i]=unit(base[i])*m*unit(component[i]);
        if(i<3)expected[12+i]=unit(emission[i]);
    }
    assert(!memcmp(actual,expected,sizeof actual));
    checks++;
}
int main(void){
    for(unsigned i=0;i<256;i++){
        float value=unit(i);
        assert(!memcmp(&value,&material_channel[i],sizeof value));
        if((1.f/255.f)*i!=value)reciprocal_changes++;
        uint8_t base[4]={i,i^17,i^42,i^125};
        uint8_t emit[4]={i^19,i^47,255-i,i};
        validate(base,0,emit,~0u);
        for(unsigned j=0;j<256;j++){
            uint8_t modulation[4]={j,j^31,j^50,j^225};
            validate(base,0,emit,j*0x01010101u);
            for(unsigned k=0;k<256;k++){
                uint32_t tint=(k<<16)|((k^221)<<24)|((k^30)<<8)|(255-k);
                validate(base,modulation,emit,tint);
            }
        }
    }
    printf("%u exact color comparisons. Rounded reciprocal would differ for %u byte values.\n",
           checks,reciprocal_changes);
    return 0;
}
