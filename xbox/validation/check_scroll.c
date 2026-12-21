// Read controlled material cases calculated by executing the supplied EE
// words. Compare float bits with the production renderer on the host.
#include <assert.h>
#include <stdio.h>
#include <math.h>
#include "uv_scroll.h"
typedef struct Case { uint32_t tick;float rate[2],offset[2]; } Case;
int main(int argc,char **argv){
    assert(argc==2&&sizeof(Case)==20);
    FILE *f=fopen(argv[1],"rb");
    assert(f);
    Case c;
    unsigned n=0;
    while(fread(&c,1,sizeof c,f)==sizeof c){
        float got[2];
        scroll_phase(c.rate,c.tick,got,got+1);
        if(memcmp(got,c.offset,8)){
            fprintf(stderr,"Mismatch at case %u tick %u rates %g/%g. Expected %a/%a and got %a/%a.\n",
                    n,c.tick,c.rate[0],c.rate[1],c.offset[0],c.offset[1],got[0],got[1]);
            return 2;
        }
        assert(fabsf(got[0])<=1&&fabsf(got[1])<=1);
        ++n;
    }
    assert(!ferror(f)&&n>=1200);fclose(f);
    unsigned used=0;
    for(unsigned i=0;i<SCROLL_SLOTS;i++)
        if(scroll_table[i].rate[0]||scroll_table[i].rate[1])used++;
    assert(used>=120&&used<SCROLL_SLOTS);
    // Advance one fast layer for a long session across timestamp wrap.
    // A float using all uptime as a single offset can now miss a frame.
    memset(scroll_table,0,sizeof scroll_table);
    const float fast[2]={7.f,-.75f};
    float u,v,before=0;
    unsigned still=0,old_still=0;
    uint32_t start=0xffff0000u;
    float legacy=0;
    for(unsigned i=0;i<3600;i++){
        uint32_t now=start+i*33u;
        scroll_phase(fast,now,&u,&v);
        float old=fast[0]*(now*.001f);
        if(i){
            float du=u-before;
            if(du<0)du+=1.f;
            assert(fabsf(du-.231f)<.000001f);
            still+=u==before;old_still+=legacy==old;
        }
        before=u;legacy=old;
    }
    assert(!still&&old_still>0);
    // Fill the table with unseen speeds and ensure the fallback does not
    // corrupt cached values or let a coordinate grow out of bounds.
    for(unsigned i=0;i<512;i++){
        const float rate[]={(i+1)*.033f,-(float)i};
        scroll_phase(rate,3985201,&u,&v);
        assert(fabsf(u)<=1&&fabsf(v)<=1);
    }
    scroll_phase(fast,start+3599*33u,&u,&v);
    assert(u==before);
    printf("%u EE cases matched, %u rate pairs resident, %zu bytes. Repeated fast offsets across tick wrap, old %u / new %u.\n",
           n,used,sizeof scroll_table,old_still,still);
    return 0;
}
