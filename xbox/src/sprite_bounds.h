#pragma once
#include <math.h>
#include "display_format.h"

// Screen-facing quads only. The field shader multiplies by view and then
// projection. At a given depth, clip x/y have symmetric limits. Include
// both 16-line margins in the vertical test and allow for a slightly
// non-orthogonal camera. A portrait or off-axis projection opts out.
typedef struct {
    float xz,yz,xw,xh,yw,yh;
} SpriteBounds;

static inline float sprite_dot(const float *a,const float *b){
    return a[0]*b[0]+a[4]*b[4]+a[8]*b[8];
}
static inline SpriteBounds sprite_limits(const float *m,const float *p,int portrait){
    SpriteBounds f={0};
    if(portrait||p[1]||p[3]||p[4]||p[7]||p[8]||p[9]||p[11]!=1.f||
       p[12]||p[13]||p[15]||!(p[0]>.1f&&p[5]>.1f))return f;
    f.xz=1.f/p[0];
    f.yz=(float)EQOAX_TV_HEIGHT/(EQOAX_FIELD_LINES*p[5]);
    // Project the right and up offsets onto each pair of side planes.
    const float cross=fabsf(sprite_dot(m,m+1));
    const float dzx=fabsf(sprite_dot(m,m+2)),dzy=fabsf(sprite_dot(m+1,m+2));
    f.xw=sprite_dot(m,m)+f.xz*dzx; f.xh=cross+f.xz*dzy;
    f.yw=cross+f.yz*dzx; f.yh=sprite_dot(m+1,m+1)+f.yz*dzy;
    return f;
}
static inline int sprite_outside(const SpriteBounds *f,const float *m,const float *p,
                                 float z,float w,float h){
    if(!f->xz)return 0;
    // Keep edge samples despite far-from-origin cancellation and subpixel
    // rounding. Use the active view row so the rotation-only sky still works.
    const float slack=.25f+.004f*z;
    const float x=p[0]*m[0]+p[1]*m[4]+p[2]*m[8]+m[12];
    if(fabsf(x)>z*f->xz+w*f->xw+h*f->xh+slack)return 1;
    const float y=p[0]*m[1]+p[1]*m[5]+p[2]*m[9]+m[13];
    return fabsf(y)>z*f->yz+w*f->yw+h*f->yh+slack;
}
