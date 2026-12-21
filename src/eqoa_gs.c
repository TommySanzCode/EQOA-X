/* Newly written host diagnostic for a subset of GS draws. No GS timing,
   local-memory address permutation or mip selection. Color target is RGBA8. */
#include "eqoa_render.h"
#include <math.h>
#include <stddef.h>

static float limit(float c) { return fminf(255,fmaxf(0,c)); }

static int64_t edge(const EqoaGSVertex *a,const EqoaGSVertex *b,int x,int y)
{
    return (int64_t)(b->x-a->x)*(y-a->y)-(int64_t)(b->y-a->y)*(x-a->x);
}

static int include_edge(const EqoaGSVertex *a,const EqoaGSVertex *b)
{
    return b->y<a->y || (a->y==b->y && b->x>a->x);
}

static int texcoord(int x,int n,unsigned mode)
{
    if (mode==1) return x<0 ? 0 : x>=n ? n-1 : x;
    return (x%n+n)%n;
}

static void sample(const EqoaGS *g,float s,float t,float *pixel)
{
    float u=s*g->tw-0.5f,v=t*g->th-0.5f;
    int x=(int)floorf(u),y=(int)floorf(v);
    /* Quantize the fractional weights to keep constant texels constant. */
    float a=floorf((u-x)*16.f)/16.f,b=floorf((v-y)*16.f)/16.f;
    for (int k=0;k<4;++k) {
        float sum=0;
        for (int j=0;j<4;++j) {
            int tx=texcoord(x+(j&1),(int)g->tw,g->clamp&3);
            int ty=texcoord(y+(j>>1),(int)g->th,(g->clamp>>2)&3);
            float weight=(j&1 ? a : 1-a)*(j&2 ? b : 1-b);
            sum+=weight*g->texels[4*(ty*g->tw+tx)+k];
        }
        pixel[k]=limit(pixel[k]*sum/128.f);
    }
}

static int alpha_pass(unsigned test,int a)
{
    int ref=(int)(test>>4&255);
    if (!(test&1)) return 1;
    switch ((test>>1)&7) {
        case 0: return 0;
        case 1: return 1;
        case 2: return a<ref;
        case 3: return a<=ref;
        case 4: return a==ref;
        case 5: return a>=ref;
        case 6: return a>ref;
        default: return a!=ref;
    }
}

static float choice(unsigned sel,float src,float dst)
{
    return (sel&3)==0 ? src : (sel&3)==1 ? dst : 0;
}

static int fragment(EqoaGS *g,size_t i,float color[4],uint32_t z,float fog)
{
    uint8_t *dest=g->rgba+4*i;
    int fail=alpha_pass(g->test,(int)color[3]) ? -1 : (int)(g->test>>12&3);
    if (fail==0) return 0;
    if ((g->test&0x4000u) && ((dest[3]>>7)!=(int)(g->test>>15&1))) return 0;
    if (g->test&65536u) {
        unsigned mode=g->test>>17&3;
        if (!mode || (mode==2 && z<g->depth[i]) || (mode==3 && z<=g->depth[i])) return 0;
    }
    if (!g->zmask && (fail<0 || fail==2)) g->depth[i]=z;
    if (fail==2) return 0;
    for (int k=0;k<3;++k) {
        float src=color[k],dst=dest[k];
        if (g->prim&32) src=(src*fog+((g->fog_color>>(8*k))&255)*(255-fog))/255;
        if (g->prim&64) {
            unsigned r=g->alpha;
            float factor=((r>>4)&3)==2 ? (float)g->alpha_fix : choice(r>>4,color[3],dest[3]);
            src=(choice(r,src,dst)-choice(r>>2,src,dst))*factor/128+choice(r>>6,src,dst);
        }
        dest[k]=(uint8_t)limit(src);
    }
    if (fail!=3) dest[3]=(uint8_t)limit(color[3]);
    return 1;
}

static int valid_draw(const EqoaGS *g, const EqoaGSVertex *v, int count)
{
    if (!g || !v || !g->rgba || !g->depth || !g->width || !g->height ||
        g->width>4096 || g->height>4096 || g->alpha_fix>255) return 0;
    if (g->prim&64) {
        for (int k=0;k<8;k+=2) if (((g->alpha>>k)&3)==3) return 0;
    }
    for (int i=0;i<count;i++) {
        if (v[i].x < -65535 || v[i].x>65535 || v[i].y < -65535 || v[i].y>65535 ||
            v[i].z>0xffffff || v[i].fog>255) return 0;
    }
    return 1;
}

/* A host line diagnostic for the untextured wire pass. Sample the dominant
   axis and leave the final endpoint for the next segment in the strip. */
int eqoa_wire_segment(EqoaGS *g, const EqoaGSVertex v[2])
{
    if (!valid_draw(g,v,2) || (g->prim&16)) return -1;
    int dx=v[1].x-v[0].x, dy=v[1].y-v[0].y;
    int steps=(int)ceil(fmax(fabs((double)dx),fabs((double)dy))/16.0);
    int count=0;
    for (int i=0;i<steps;i++) {
        double t=(double)i/steps;
        int x=(int)floor((v[0].x+t*dx)/16), y=(int)floor((v[0].y+t*dy)/16);
        if (x<0 || y<0 || (unsigned)x>=g->width || (unsigned)y>=g->height) continue;
        float color[4];
        for (int k=0;k<4;k++)
            color[k]=(float)((g->prim&8) ? (1-t)*v[0].color[k]+t*v[1].color[k] : v[1].color[k]);
        uint32_t z=(uint32_t)((1-t)*v[0].z+t*v[1].z+0.5);
        float fog=(float)((1-t)*v[0].fog+t*v[1].fog);
        count+=fragment(g,(size_t)y*g->width+x,color,z,fog);
    }
    return count;
}

int eqoa_triangle(EqoaGS *g, const EqoaGSVertex v[3])
{
    if (!valid_draw(g,v,3)) return -1;
    if ((g->prim&16) && (!g->tw || !g->th || !g->texels || g->tw>2048 ||
                         g->th>2048 || (g->clamp&10))) return -1;
    int left=(int)g->width,top=(int)g->height,right=-1,bottom=-1;
    for (int j=0;j<3;++j) {
        int x=v[j].x,y=v[j].y;
        if (x/16<left) left=x/16;
        if (y/16<top) top=y/16;
        if (x/16>right) right=x/16;
        if (y/16>bottom) bottom=y/16;
    }
    const EqoaGSVertex *a=&v[0],*b=&v[1],*c=&v[2];
    int64_t area=edge(a,b,c->x,c->y);
    if (!area) return 0;
    if (area<0) { a=&v[1]; b=&v[0]; area=-area; }
    int count=0;
    for (int y=top<0?0:top;y<=bottom && y<(int)g->height;++y) {
        for (int x=left<0?0:left;x<=right && x<(int)g->width;++x) {
            int px=x*16+8,py=y*16+8;
            int64_t e=edge(b,c,px,py),f=edge(c,a,px,py),h=edge(a,b,px,py);
            if (e<0 || f<0 || h<0 || (!e && !include_edge(b,c)) ||
                (!f && !include_edge(c,a)) || (!h && !include_edge(a,b))) continue;
            double u=(double)e/area,w=(double)f/area,t=(double)h/area;
            float color[4];
            for (int k=0;k<4;++k)
                color[k]=(float)((g->prim&8) ? u*a->color[k]+w*b->color[k]+t*c->color[k] : c->color[k]);
            if (g->prim&16) {
                double q=u*a->q+w*b->q+t*c->q;
                if (q==0) continue;
                double s=(u*a->s+w*b->s+t*c->s)/q,r=(u*a->t+w*b->t+t*c->t)/q;
                if (!isfinite(s) || !isfinite(r) || fabs(s)>65536 || fabs(r)>65536) return -1;
                sample(g,(float)s,(float)r,color);
            }
            uint32_t z=(uint32_t)(u*a->z+w*b->z+t*c->z+0.5);
            float fog=(float)(u*a->fog+w*b->fog+t*c->fog);
            count+=fragment(g,(size_t)y*g->width+x,color,z,fog);
        }
    }
    return count;
}
