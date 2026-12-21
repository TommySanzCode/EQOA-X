// Verify against independent simulated GPU memory, including writes from
// paths which have no cache records. Each object version owns a fixed
// vertex count. Colors and geometry can only change by acquiring a new ID.
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <scenery_pages.h>
#ifdef GAP
#include <page_gap.h>
#endif

enum { COUNT=192, SIZE=65536 };
static struct { unsigned version,count; } object[COUNT];
// One payload marker per 32-byte vertex. Simulate the real 144-byte
// HUD write at the head of the same array without scaling its length.
typedef struct {uint32_t marker,pad[7];} TestVertex;
static TestVertex memory[2][SIZE];
static SceneryPages cache;
static uint32_t seed=237839;
static unsigned actual,walked,skipped,wrapped,misses;
static uint32_t mix32(void){
    seed^=seed<<13;seed^=seed>>17;seed^=seed<<5;
    return seed;
}
static uint32_t payload(unsigned ver,unsigned i){
    return ver*0x85ebca6bu^i*2246822519u;
}
static void fresh(unsigned id){
    object[id].version=pages_new(&cache);
    object[id].count=1+(mix32()%(id%17?488:3136));
}
static void play(unsigned size,int spill){
    for(unsigned id=0;id<COUNT;id++)fresh(id);
    unsigned clip=0;
    for(unsigned frame=0;frame<192;frame++){
        pages_begin(&cache);
        unsigned bank=0,cursor=5;
#ifdef GAP
#ifdef SCENERY_PACKED
        unsigned budget=spill?8192:0;
#else
        unsigned budget=spill?4096:0;
#endif
#endif
        if(!(frame%7))clip=mix32()%COUNT;
        if(!(frame%9))memset(memory[0],0,4*36);
        if(frame%13==1)continue; // menu
        for(unsigned j=0;j<COUNT;j++){
            unsigned id=(j+clip)%COUNT;
            if(!(mix32()%45))fresh(id); // relight or replace
            if(frame%5==2&&j%8==0)continue; // occlusion
            unsigned n=object[id].count;
            int raw=(j%10==2)||(mix32()%101==0);
#ifdef SCENERY_PACKED
            cursor+=(cursor&1u);
#else
            if(spill)cursor=((cursor+128)>>7)<<7;
#endif
            if(cursor+n>size){
                if(spill&&!bank)bank=1;
                else{pages_wrap(&cache,bank);wrapped++;}
                cursor=5;
            }
            assert(cursor+n<=size);
            if(raw){
                // Conservative full range for clipped, moving, or sparse
                // triangles. The next page may start after an odd stride.
                memset(memory[bank]+cursor,0x52,n*sizeof(TestVertex));
            }else{
                uint32_t ver=object[id].version;
#ifdef GAP
                unsigned ahead=pages_gap(&cache,bank,cursor,ver,size,n,budget);
                assert(ahead<=budget&&cursor+ahead+n<=size);
#ifdef SCENERY_PACKED
                assert(ahead<=4096);
#else
                assert(ahead<=1024&&!(ahead&127));
#endif
                budget-=ahead;cursor+=ahead;
#endif
                int same=pages_match(&cache,bank,cursor,ver);
                if(same){
                    actual++;
                    for(unsigned i=0;i<n;i++)assert(memory[bank][cursor+i].marker==payload(ver,i));
                    skipped+=n;
                }else{
                    misses++;
                    for(unsigned i=0;i<n;i++)memory[bank][cursor+i].marker=payload(ver,i);
                }
                walked+=n;
            }
            cursor+=n;
        }
        memset(memory[bank],0xcc,4*36);
    }
}
int main(void){
    assert(!pages_match(&cache,0,0,1));
#ifdef SCENERY_PACKED
    assert(!pages_match(&cache,1,4,1));
    assert(!pages_match(&cache,1,5,513));
    pages_begin(&cache);
    assert(!pages_match(&cache,1,6,513)); // stale location
    assert(!pages_match(&cache,1,5,1)); // different tag in same slot
    memset(&cache,0,sizeof cache);
#else
    assert(!pages_match(&cache,1,5,1));
#endif
    assert(!pages_match(&cache,0,SIZE,1));
    assert(!pages_match(&cache,0,128,0));
    for(unsigned n=8192;n<=SIZE;n*=2){
        play(n,0);play(n,1);
    }
    assert(actual>5000&&misses>10000&&wrapped>1000&&skipped>1000000);
    uint32_t version=pages_new(&cache);
    assert(!pages_match(&cache,0,128,version));
    pages_begin(&cache);
    assert(!pages_match(&cache,1,128,version));
    assert(pages_match(&cache,0,128,version));
    pages_wrap(&cache,0);
    assert(!pages_match(&cache,0,128,version));
    cache.serial=UINT32_MAX-1u;
    assert(pages_new(&cache)==UINT32_MAX);
    assert(pages_new(&cache)==UINT32_MAX);
    for(unsigned i=0;i<4;i++){
        pages_begin(&cache);
        assert(!pages_match(&cache,0,128,pages_new(&cache)));
    }
    printf("%u draws reused, %u misses, %u wraps, %u of %u vertices skipped and verified.\n",
           actual,misses,wrapped,skipped,walked);
    return 0;
}
