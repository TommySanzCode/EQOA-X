#pragma once
#include <string.h>

// The CPU canvas borrows collision scratch, so its previous contents are
// undefined. Never sample an untouched tile. Only the GPU texture persists.
enum { HUD_COLS=20, HUD_ROWS=60, HUD_WIDTH=640, HUD_TILE=32, HUD_HEIGHT=8 };
typedef struct {
    unsigned current[HUD_ROWS],previous[HUD_ROWS];
    int partial,valid;
} HudTiles;

static inline void hud_zero(unsigned *pixels,unsigned col,unsigned band){
    unsigned *dst=pixels+band*HUD_HEIGHT*HUD_WIDTH+col*HUD_TILE;
    for(unsigned i=0;i<HUD_HEIGHT;i++)memset(dst+i*HUD_WIDTH,0,HUD_TILE*sizeof(unsigned));
}
static inline void hud_touch(unsigned *pixels,unsigned *tiles,unsigned x,unsigned y){
    unsigned band=y/HUD_HEIGHT,col=x/HUD_TILE,bit=1u<<col;
    if(!(tiles[band]&bit)){
        hud_zero(pixels,col,band);
        tiles[band]|=bit;
    }
}
// Call with a clipped, nonempty rectangle. Pixel writes can use hud_touch instead.
static inline void hud_rect(unsigned *pixels,unsigned *tiles,unsigned x,unsigned y,unsigned w,unsigned h){
    for(unsigned b=y/HUD_HEIGHT;b<=(y+h-1)/HUD_HEIGHT;b++)
        for(unsigned t=x/HUD_TILE;t<=(x+w-1)/HUD_TILE;t++)
            hud_touch(pixels,tiles,t*HUD_TILE,b*HUD_HEIGHT);
}
static inline unsigned hud_transfer(HudTiles *state,unsigned *dst,unsigned *src){
    const unsigned full=(1u<<HUD_COLS)-1;
    if(!state->partial){
        memcpy(dst,src,HUD_WIDTH*480*sizeof(unsigned));
        state->valid=0;
        return HUD_WIDTH*480*sizeof(unsigned);
    }
    unsigned bytes=0;
    for(unsigned b=0;b<HUD_ROWS;b++){
        unsigned now=state->current[b],old=state->valid?state->previous[b]:full;
        // Clear vanished text, indicators and icons, including additive RGB
        // with zero coverage. Skip tile runs empty in both consecutive frames.
        unsigned gone=old&~now;
        while(gone){
            unsigned col=__builtin_ctz(gone);
            hud_zero(src,col,b);
            gone&=gone-1;
        }
        unsigned used=now|old;
        while(used){
            unsigned first=__builtin_ctz(used),n=__builtin_ctz(~(used>>first));
            unsigned at=b*HUD_HEIGHT*HUD_WIDTH+first*HUD_TILE;
            for(unsigned j=0;j<HUD_HEIGHT;j++,at+=HUD_WIDTH)
                memcpy(dst+at,src+at,n*HUD_TILE*sizeof(unsigned));
            used&=~(((1u<<n)-1)<<first);
            bytes+=HUD_HEIGHT*n*HUD_TILE*sizeof(unsigned);
        }
        state->previous[b]=now;
    }
    state->valid=1;
    return bytes;
}

// Consecutive runs sharing both X edges can be drawn as one rectangle.
// Forty quads fit a single 240-index submission. The texture is still
// maintained in full so crowded frames can use the original single quad.
enum { HUD_BOXES=40 };
typedef struct {unsigned short x0,y0,x1,y1;} HudBox;
static inline unsigned hud_boxes(const HudTiles *state,HudBox *boxes,unsigned capacity){
    if(!state->partial||!capacity)return 0;
    if(capacity>HUD_BOXES)capacity=HUD_BOXES;
    // Group four bands only if the exact plan was too fragmented. Any
    // added texels are already transparent after hud_transfer.
    for(unsigned step=1;step<=4;step*=4){
        unsigned last[HUD_COLS]={0},count=0,tiles=0;
        for(unsigned b=0;b<HUD_ROWS;b+=step){
            unsigned row=state->current[b];
            for(unsigned j=1;j<step;j++)row|=state->current[b+j];
            while(row){
                unsigned col=__builtin_ctz(row),len=__builtin_ctz(~(row>>col));
                row&=~(((1u<<len)-1u)<<col);
                tiles+=len*step;
                const unsigned x1=(col+len)*HUD_TILE,y=b*HUD_HEIGHT;
                const unsigned prev=last[col];
                if(prev&&boxes[prev-1].y1==y&&boxes[prev-1].x1==x1){
                    boxes[prev-1].y1+=step*HUD_HEIGHT;
                    continue;
                }
                if(count>=capacity)goto fragmented;
                HudBox q={ (unsigned short)(col*HUD_TILE),(unsigned short)y,
                           (unsigned short)x1,(unsigned short)(y+step*HUD_HEIGHT) };
                boxes[count++]=q;last[col]=count;
            }
        }
        // Also fall back for large menu-like overlays with little to save.
        return tiles*4u<HUD_ROWS*HUD_COLS*3u?count:0;
fragmented:;
    }
    return 0;
}
