// Decode incrementing method packets, including implicit writes to 1b10 and 1b14.
// Host-only check. No driver, GPU or player data is needed.
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "nv_regs.h"
#include "media.h"
#ifdef TEST_NEAR_LAYERS
#include <near_texture.h>
#endif

static uint32_t commands[128];
static void pb_push(uint32_t *p,unsigned reg,unsigned count){*p=reg|(count<<18);}
static uint32_t *pb_push1(uint32_t *p,unsigned reg,unsigned a){
    pb_push(p,reg,1);p[1]=a;return p+2;
}
static uint32_t *pb_push2(uint32_t *p,unsigned reg,unsigned a,unsigned b){
    pb_push(p,reg,2);p[1]=a;p[2]=b;return p+3;
}

static uint32_t *pb_push4(uint32_t *p,unsigned reg,unsigned a,unsigned b,unsigned c,unsigned d){
    pb_push(p,reg,4);p[1]=a;p[2]=b;p[3]=c;p[4]=d;return p+5;
}

// Class 0x97 rules from envytools hwtest/pgraph_class_kelvin.cc,
// MthdKelvinTexControlB and MthdKelvinTexFilter.
static int valid_pitch(uint32_t v){return !(v&65535u) && (v>>16)>=8;}
static int valid_filter(uint32_t v){
    unsigned kernel=(v>>13)&7, minify=(v>>16)&255, magnify=(v>>24)&15;
    return (kernel==1||kernel==2) && minify>=1 && minify<=7 &&
           (magnify==1||magnify==2||magnify==4);
}

static void verify(const uint32_t *end,unsigned pitch,unsigned filter,unsigned rect,unsigned addr){
    unsigned pitches=0,filters=0,rects=0,addresses=0;
    assert(end<=commands+128);
    for(const uint32_t *p=commands;p<end;){
        unsigned cmd=*p++,n=(cmd>>18)&2047u,reg=cmd&0x1fffu;
        assert(n && n<=(unsigned)(end-p) && !(cmd&0x40000000u));
        for(unsigned i=0;i<n;i++,reg+=4){
            unsigned v=*p++;
            if(reg==0x1b08){assert(v==addr);addresses++;}
            if(reg==0x1b10){assert(valid_pitch(v) && (v>>16)==pitch);pitches++;}
            if(reg==0x1b14){assert(valid_filter(v) && v==filter);filters++;}
            if(reg==0x1b1c){assert(v==rect);rects++;}
        }
    }
    assert(pitches==1 && filters==1 && rects==1 && addresses==1);
}

static unsigned white[256],palette_memory[256];
#define field_begin(reserve) (assert((reserve)<=128),commands)
#ifdef TEST_TEXTURE_INK
// Baseline, unpainted texture, shared with the world and actor probes.
static const struct {unsigned cloth;} ink={0};
#endif
#define texture_address(kind,s,...) ((s)->bytes?palette_memory:NULL)
#define wardrobe_palette(trim,paint) palette_memory
static void verify_binding(unsigned size,unsigned mips,int loaded,unsigned mode){
    static const unsigned expected[]={0x010101,0x010103,0x010301,0x010303};
    Surface sample={.width=size,.height=32,.mips=mips,.bytes=loaded?4096:0,.wrap=mode};
    const Surface *s=&sample;
    struct {unsigned palette,address,format,wrap,valid,filter;} bound={0};
#ifdef TEST_NEAR_LAYERS
    unsigned kind=MEDIA_WORLD;
#endif
    int trim=0;
    #include "material.inc"
    unsigned row=loaded&&size>64?size:64;
    verify(p,row,loaded&&mips>1?0x02062000u:0x02022000u,loaded?((size<<16)|32):0x00100010,expected[mode]);
}
#ifdef TEST_NEAR_LAYERS
#include "check_near_layers.inc"
#ifdef TEST_ACTOR_LAYERS
#include "check_actor_layers.inc"
#endif
#endif
static unsigned drawing_mesh,sprite_calls;
static void material(unsigned kind,const Surface *s,const Place *place,unsigned tint,const CostumeLayer *paint){
    assert(kind==MEDIA_SKY&&s->wrap==3&&place->color[3]==255&&tint==0xffffffffu&&paint==NULL);
    verify_binding(s->width,s->mips,1,s->wrap);
    sprite_calls++;
}
#include "sprite.inc"
static void verify_coverage(void){
    uint32_t *p=commands;
    #include "faces.inc"
    assert(p==commands+6&&commands[1]==0x901&&commands[3]==0x405&&commands[5]==0);
    struct {unsigned valid,tests;} bound={0};
    for(unsigned mesh=0;mesh<2;++mesh){
        drawing_mesh=mesh;
        for(unsigned kind=0;kind<MEDIA_FILES;++kind)for(unsigned alpha=0;alpha<=1;++alpha)
        for(unsigned blend=0;blend<=4;++blend){
            Surface sample={.blend=blend,.alpha=alpha};
            const Surface *s=&sample;
            p=commands;
            bound.valid=0;
            #include "coverage.inc"
            assert(p==commands+16&&commands[1]==mesh&&commands[3]==alpha&&commands[4]==!!blend);
            assert((commands[5]&0x1fff)==NV097_SET_ALPHA_FUNC);
            assert(commands[6]==(mesh&&!blend?0x206:0x204));
            assert(commands[7]==(mesh&&!blend?128:blend?0:63));
            assert(commands[13]==(!blend&&kind!=MEDIA_SKY));
            assert(commands[15]==(kind!=MEDIA_SKY));
            if(mesh&&!blend&&alpha)for(unsigned a=0;a<=255;a++)
                assert((a>=commands[7])==(a>=128));
            bound.valid=1;
            uint32_t *before=p;
            {
                #include "coverage.inc"
            }
            assert(p==before);
            // A sprite override dirties only the material tests in 14m.
            bound.tests|=1u<<31;
            {
                #include "coverage.inc"
            }
            assert(p==before+14&&before[11]==(!blend&&kind!=MEDIA_SKY)&&before[13]==(kind!=MEDIA_SKY));
            before=p;
            drawing_mesh=!mesh;
            {
                #include "coverage.inc"
            }
            assert(p==before+16&&before[1]==!mesh);
            drawing_mesh=mesh;
        }
    }
    puts("Cutout, blend, depth, winding and mesh to sprite transitions passed.");
}
static void overlay(void){
    unsigned *ui_texture=palette_memory;
    uint32_t *p=commands;
    #include "ui.inc"
    verify(p,640*4,0x01012000u,(640<<16)|480,0x030303);
}
int main(void){
    // Build 05 crash pair, single-level filter and nearest UI filter.
    assert(!valid_pitch(0) && !valid_filter(0x02060000));
    assert(!valid_filter(0x02020000) && !valid_filter(0x01010000));
    unsigned count=0;
    for(unsigned size=1;size<=4096;size*=2){
        for(unsigned mode=0;mode<4;mode++){
            verify_binding(size,1,1,mode);
            verify_binding(size,3,1,mode);
            count+=2;
        }
    }
    verify_binding(256,3,0,0);
    const Surface sprite={.wrap=1,.width=64,.height=32,.mips=2,.bytes=4096};
    drawing_mesh=1;
    sprite_material(MEDIA_SKY,&sprite);
    assert(!drawing_mesh);
    assert(sprite_calls==1&&sprite.wrap==1);
    verify_coverage();
#ifdef TEST_NEAR_LAYERS
    verify_near_layers();
#endif
#ifdef TEST_ACTOR_LAYERS
    verify_actor_layers();
#endif
    overlay();
    printf("Rejected Build 05 zero pitch and all three old filters. Passed %u indexed bindings, white fallback, legacy sprite and UI.\n",count);
}
