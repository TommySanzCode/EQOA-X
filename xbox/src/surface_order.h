#pragma once
// Partition the complete 640 x 480 field into 16 x 12 cells. No clipping
// and no depth assumption. Two submissions may be combined only when
// every intervening draw occupies a disjoint part of the screen.
#include <stdint.h>
#include <string.h>
typedef struct TileRange {unsigned left,right,top,bottom;} TileRange;
typedef struct TileOrder {uint16_t index[12][16];} TileOrder;
static unsigned tile_index(float p,unsigned extent){
    if(!(p>0))return 0;
    if(p>=extent)return extent-1;
    return (unsigned)p;
}
static TileRange projected_range(const float *m,const float *lo,const float *hi){
    // Clip-space intervals enclose all eight corners. Give the float
    // transforms a quarter world unit of play on each axis, plus a
    // raster guard. Use the whole viewport if the box meets the eye.
    float a[4],b[4];
    const TileRange full={0,15,0,11};
    for(unsigned i=0;i<4;++i){
        if(i==2)continue;
        float low=m[12+i],high=low;
        for(unsigned j=0;j<3;++j){
            float t=m[4*j+i];
            float x=lo[j]-.25f,y=hi[j]+.25f;
            low+=t*(t<0?y:x);
            high+=t*(t<0?x:y);
        }
        if(!(low<=high&&low>=-1e8f&&high<=1e8f))return full;
        a[i]=low;b[i]=high;
    }
    if(!(a[3]>.5f))return full;
    float near_k=1.f/a[3],far_k=1.f/b[3];
    // Y grows upwards in this grid. Mirroring the entire grid preserves
    // overlap. Four pixels on either side also cover rasterization error.
    float x0=a[0]*(a[0]<0?near_k:far_k),x1=b[0]*(b[0]>0?near_k:far_k);
    float y0=a[1]*(a[1]<0?near_k:far_k),y1=b[1]*(b[1]>0?near_k:far_k);
    TileRange box={tile_index(7.9f+8.f*x0,16),tile_index(8.1f+8.f*x1,16),
                   tile_index(5.9f+5.6f*y0,12),tile_index(6.1f+5.6f*y1,12)};
    return box;
}
// Group numbers are one-based and indicate actual draw order. A cell
// always holds the last group that touched it. Adding a new piece to the
// end of that group also preserves triangle order inside the group.
static unsigned latest_group(const TileOrder *order,TileRange box){
    unsigned highest=0;
    for(unsigned row=box.top;row<=box.bottom;++row)
        for(unsigned x=box.left;x<=box.right;++x)
            if(order->index[row][x]>highest)highest=order->index[row][x];
    return highest;
}
static void occupy_tiles(TileOrder *order,TileRange box,unsigned id){
    for(unsigned row=box.top;row<=box.bottom;++row)
        for(unsigned x=box.left;x<=box.right;++x)
            order->index[row][x]=(uint16_t)id;
}
