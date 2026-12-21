/* RStrip 013d and clipped polygon helpers. The scalar projection preserves
   observable vertex fields. It does not model the VU scheduling pipeline. */
#include "eqoa_render.h"
#include <math.h>

static EqoaVec transform(const EqoaVec *matrix, EqoaVec v)
{
    EqoaVec result;
    for (int k=0;k<4;++k) {
        float x=matrix[0].lane[k]*v.lane[0];
        for (int j=1;j<4;++j) x+=matrix[j].lane[k]*v.lane[j];
        result.lane[k]=x;
    }
    return result;
}

static unsigned planes(EqoaVec p)
{
    float w=fabsf(p.lane[3]);
    unsigned mask=0;
    for (int k=0;k<3;++k) {
        if (p.lane[k]>w) mask|=1u<<(k*2);
        if (p.lane[k]<-w) mask|=2u<<(k*2);
    }
    return mask;
}

static int divide_vertex(EqoaProjected *out, EqoaVec h)
{
    if (h.lane[3]==0) return -1;
    float q=1.f/h.lane[3];
    for (int k=0;k<3;++k) out->screen.lane[k]=h.lane[k]*q;
    out->screen.lane[3]=out->uv.lane[3];
    out->uv.lane[2]=q;
    return 0;
}

int eqoa_transform_vertex(const EqoaGlobals *g, const EqoaInput *v, EqoaProjected *out)
{
    if (!g || !v || !out) return -1;
    const EqoaVec *m=g->row;
    EqoaVec p=v->position;
    p.lane[3]=1;
    EqoaVec screen=transform(m,p);
    out->clip=transform(m+4,p);
    out->uv=v->uv;
    const float *fog=m[19].lane;
    float f=screen.lane[3]*fog[0]+fog[1];
    out->uv.lane[3]=fminf(fog[3],fmaxf(fog[2],f));
    if (divide_vertex(out,screen)<0) return -1;

    /* OPMULA, MADDA.x and OPMSUB combine the permuted light at q12. */
    const float *n=v->normal.lane, *sun=m[12].lane, *point=m[13].lane;
    float direct=fminf(0,(n[1]*sun[2]+n[0]*sun[0])-sun[1]*n[2]);
    float d[3];
    for (int j=0;j<3;++j) d[j]=point[j]-p.lane[j];
    float r2=(d[2]*d[2]+d[1]*d[1])+d[0]*d[0];
    float inv=r2>0 ? 1.f/sqrtf(r2) : 0;
    float dot=(d[2]*n[2]+d[1]*n[1])+d[0]*n[0];
    /* 016e multiplies squared distance by ERLENG before the cutoff. */
    float intensity=(1.f-fminf(1,(r2*point[3])*inv))*fmaxf(0,dot*inv);
    out->color=v->color;
    for (int k=0;k<3;++k) {
        float c=(v->color.lane[k]+m[17].lane[k])-m[15].lane[k]*direct;
        out->color.lane[k]=fminf(1,c+m[16].lane[k]*intensity);
    }
    return (int)planes(out->clip);
}

static EqoaVec lerp(EqoaVec a, EqoaVec b, float t)
{
    for (int j=0;j<4;++j) a.lane[j]+=(b.lane[j]-a.lane[j])*t;
    return a;
}

/* 04f2: Z+, Z-, X+, X-, Y+, Y-. 069b emits each inside endpoint and
   each crossing. 0754 projects the intersections after all plane passes. */
int eqoa_clip_triangle(const EqoaGlobals *g, const EqoaProjected in[3], EqoaProjected out[10])
{
    static const unsigned order[]={16,32,1,2,4,8};
    if (!g || !in || !out) return -1;
    EqoaProjected work[10];
    int n=3;
    for (int i=0;i<n;++i) out[i]=in[i];
    for (int j=0;j<6 && n;++j) {
        unsigned mask=order[j];
        int axis=(j/2+2)%3, count=0;
        float sign=(j&1) ? 1.f : -1.f;
        for (int i=0;i<n;++i) {
            EqoaProjected a=out[i],b=out[(i+1)%n];
            unsigned u=planes(a.clip)&mask, v=planes(b.clip)&mask;
            if (!u) {
                if (count>=10) return -1;
                work[count++]=a;
            }
            if (u==v) continue;
            if (count>=10) return -1;
            if (a.clip.lane[axis]<b.clip.lane[axis]) {
                EqoaProjected tmp=a; a=b; b=tmp;
            }
            float da=a.clip.lane[axis]+a.clip.lane[3]*sign;
            float db=b.clip.lane[axis]+b.clip.lane[3]*sign;
            if (da==db) return -1;
            float t=da/(da-db);
            EqoaProjected *p=&work[count++];
            p->clip=lerp(a.clip,b.clip,t);
            p->uv=lerp(a.uv,b.uv,t);
            p->color=lerp(a.color,b.color,t);
            if (divide_vertex(p,transform(g->row+8,p->clip))<0) return -1;
        }
        n=count;
        for (int i=0;i<n;++i) out[i]=work[i];
    }
    return n;
}
