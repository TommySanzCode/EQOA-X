#pragma once
// VIMaterial::Process, 0x00818f70. The elapsed time is the signed low
// word of the tick difference. The PS2 subtracts a truncated integer
// only *outside* [-1,1]. Keep the exact endpoints and the sign.
#include <stdint.h>
#include <string.h>
typedef struct ScrollPhase {
    float rate[2],offset[2];
    uint32_t tick;
} ScrollPhase;
enum { SCROLL_SLOTS=256 };
static ScrollPhase scroll_table[SCROLL_SLOTS];
static float scroll_step(float delta,float rate,float previous){
    float x=previous+rate*delta;
    if(x>=-1.f&&x<=1.f)return x;
    // Every larger representable single already has zero fraction.
    // Also keep invalid data away from a float-to-int conversion.
    if(!(x>-8388608.f&&x<8388608.f))return 0.f;
    return x-(float)(int)x;
}
static void scroll_phase(const float rate[2],uint32_t tick,float *u,float *v){
    *u=*v=0;
    if(!rate[0]&&!rate[1])return;
    // The exported layers have lost the original material handles.
    // Share a clock among equal rates to keep adjacent surfaces aligned.
    // An unknown rate beyond capacity uses a stateless bounded fallback.
    uint32_t keys[2];
    memcpy(keys,rate,sizeof keys);
    uint32_t start=(keys[0]*2654435761u+keys[1]*2246822519u)>>24;
    for(unsigned k=0;k<SCROLL_SLOTS;k++){
        ScrollPhase *s=scroll_table+((start+k)&(SCROLL_SLOTS-1));
        if(!s->rate[0]&&!s->rate[1]){
            s->rate[0]=rate[0];s->rate[1]=rate[1];
        }else if(s->rate[0]!=rate[0]||s->rate[1]!=rate[1])continue;
        if(tick!=s->tick){
            float dt=(int32_t)(tick-s->tick)*.001f;
            s->offset[0]=scroll_step(dt,rate[0],s->offset[0]);
            s->offset[1]=scroll_step(dt,rate[1],s->offset[1]);
            s->tick=tick;
        }
        *u=s->offset[0];*v=s->offset[1];
        return;
    }
    *u=scroll_step((int32_t)tick*.001f,rate[0],0);
    *v=scroll_step((int32_t)tick*.001f,rate[1],0);
}
