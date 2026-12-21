// The production clipper runs unmodified. The recorder copies submitted
// triangles before poisoning each reused vertex bank.
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "sky.h"
#include "near_texture.h"
#include "water_vertex.inc"
SceneWeather lighting;
static Vertex model[3],gpu[2048],out[128];
static float near_plane=.1f,depths[3];
static unsigned remap[3],frame_index_words[768],gpu_next=4,vertex_limit;
static unsigned recorded,wraps,full,stress,triangles,cases;
static unsigned emit(const Vertex *v){
    assert(gpu_next>=4&&gpu_next<vertex_limit);
    gpu[gpu_next]=*v;
    return gpu_next++;
}
static void submit(unsigned n){
    assert(n<=768&&n%3==0);
    if(n>=760)++full;
    for(unsigned i=0;i<n;i++){
        unsigned k=frame_index_words[i];
        assert(k>=4&&k<gpu_next&&isfinite(gpu[k].pos[0]));
        if(!stress){assert(recorded<128);out[recorded++]=gpu[k];}
        else assert(gpu[k].normal[3]>=.125f&&gpu[k].normal[3]<=1.f);
    }
    triangles+=n/3;
}
static void wait_and_wrap(void){
    ++wraps;
    memset(gpu,0xff,vertex_limit*sizeof *gpu);
    gpu_next=4;
}
static void material(unsigned k,const Surface *s,const Place *p,unsigned tint,void *paint){abort();}
#include "clip_triangles.h"

// Triangle area in a fixed plane. Use XZ for the actual Halas surface and
// XY for synthetic depth triples, including ones exactly on a split plane.
static unsigned axis;
static double area(const Vertex *a,const Vertex *b,const Vertex *c){
    return ((double)b->pos[0]-a->pos[0])*((double)c->pos[axis]-a->pos[axis])
          -((double)c->pos[0]-a->pos[0])*((double)b->pos[axis]-a->pos[axis]);
}
static double visible_area(void){
    double a=depths[0],b=depths[1],c=depths[2],p=near_plane;
    if(a>b){double t=a;a=b;b=t;}
    if(b>c){double t=b;b=c;c=t;}
    if(a>b){double t=a;a=b;b=t;}
    if(a>=p)return 1;
    if(c<=p)return 0;
    // Remove the small triangle at the near corner, or retain the one at
    // the far corner. Independent of the clipper's polygon construction.
    return p<=b?1.-(p-a)*(p-a)/((b-a)*(c-a)):(c-p)*(c-p)/((c-a)*(c-b));
}
static double oracle(double z){
    return fmin(1.,fmax(0.,(lighting.far_z-z)/(lighting.far_z-lighting.near_z)));
}
static float shader(float z){
    float inv=1.f/fmaxf(.001f,lighting.far_z-lighting.near_z);
    return fminf(1.f,fmaxf(0.f,z*(-inv)+inv*lighting.far_z));
}
static double area_error,fog_error,attribute_error;
static void check(const unsigned t[3]){
    recorded=0;
    int single=1;
    memset(remap,0,sizeof remap);
    unsigned before=wraps;
    submit(sheet_triangle(t,0,3,&single));
    assert(single==(before==wraps));
    const Vertex *a=model+t[0],*b=model+t[1],*c=model+t[2];
    double base=area(a,b,c),sum=0;
    for(unsigned j=0;j<recorded;j+=3){
        double q=area(out+j,out+j+1,out+j+2)/base;
        assert(q>=0); // preserve the winding of both the top and underside
        sum+=q;
        double zsum=0,fsum=0;
        for(unsigned k=j;k<j+3;k++){
            const Vertex *v=out+k;
            double x=area(v,b,c)/base,y=area(a,v,c)/base,z=area(a,b,v)/base;
            assert(x>=-1e-5&&y>=-1e-5&&z>=-1e-5);
            for(unsigned p=0;p<6;p++){
                const float *u=p<4?a->normal:a->texcoord,*w=p<4?b->normal:b->texcoord;
                const float *r=p<4?c->normal:c->texcoord,*s=p<4?v->normal:v->texcoord;
                unsigned h=p<4?p:p-4;
                double err=fabs(s[h]-(x*u[h]+y*w[h]+z*r[h]));
                assert(err<2e-5);
                attribute_error=fmax(attribute_error,err);
            }
            float d=v->pos[2]-(axis==2?4375.f:0.f);
            assert(d>=near_plane-.0003f);
            double expected=x*depths[t[0]]+y*depths[t[1]]+z*depths[t[2]];
            assert(fabs(d-expected)<.0003);
            float f=shader(d);
            assert(fabs(f-oracle(expected))<.00002);
            zsum+=d;fsum+=f;
        }
        // A fragment interpolated inside a band must no longer receive
        // near-water light beyond the far fog boundary.
        double err=fabs(fsum/3-oracle(zsum/3));
        fog_error=fmax(fog_error,err);
        assert(err<.00002);
    }
    double err=fabs(sum-visible_area());
    assert(err<1e-5);
    area_error=fmax(area_error,err);
    ++cases;
}
static int contains(const Vertex *list,unsigned n,const Vertex *v){
    for(unsigned i=0;i<n;i++)if(!memcmp(list+i,v,sizeof *v))return 1;
    return 0;
}
static void both(void){
    const unsigned fwd[]={0,1,2},rev[]={2,1,0};
    Vertex saved[128];
    check(fwd);
    unsigned n=recorded;memcpy(saved,out,n*sizeof *out);
    check(rev);
    assert(n==recorded);
    // Reversing a polygon can change its fan diagonal, but every shared
    // crossing must still be bit-identical, including alpha and UV.
    for(unsigned i=0;i<n;i++){
        assert(contains(saved,n,out+i));
        assert(contains(out,n,saved+i));
    }
}
static void halas(void){
    axis=2;
    // w0 zone 13, room 365. Exact plane, positions and unscaled UVs from
    // the two triangles at y=48.6875. Vary light and alpha for this test.
    const Vertex p[]={
        {{13125,48.6875f,4500},{.2f,.1f,.3f,.125f},{.5625f,.25f}},
        {{13125,48.6875f,4375},{1,.5f,.4f,1},{.5625f,.1875f}},
        {{13000,48.6875f,4500},{.3f,.6f,.2f,.5f},{.5f,.25f}},
        {{13000,48.6875f,4375},{.8f,.3f,.9f,.4f},{.5f,.1875f}}};
    Vertex first[128];unsigned n=0;
    for(unsigned j=0;j<2;j++){
        unsigned order[2][3]={{0,1,2},{2,1,3}};
        for(unsigned i=0;i<3;i++){
            model[i]=p[order[j][i]];
            depths[i]=model[i].pos[2]-4375.f;
        }
        both();
        if(!j){n=recorded;memcpy(first,out,n*sizeof *out);}
    }
    for(unsigned i=0;i<=4;i++){
        float z=near_plane+(20.f-near_plane)*(.25f*i);
        Vertex v=near_edge(p+1,0,p+2,125,z);
        assert(contains(first,n,&v)&&contains(out,recorded,&v));
    }
    assert(shader(125.f)==0&&shader(20.f)==0);
    printf("Halas 125-unit tile: both faces and windings, 5 linked crossings. At depth 20 old visibility %.3f, split %.3f.\n",
           shader(near_plane)*(125.f-20.f)/(125.f-near_plane),shader(20.f));
}
int main(void){
    vertex_limit=13;lighting.submerged=1;lighting.far_z=20;
    halas();
    axis=1;
    model[0].pos[0]=model[0].pos[1]=0;
    model[1].pos[0]=125;model[1].pos[1]=0;
    model[2].pos[0]=0;model[2].pos[1]=125;
    for(unsigned mode=0;mode<3;mode++){
        lighting.near_z=mode?3:0;lighting.submerged=mode!=2;
        float a=fmaxf(near_plane,lighting.near_z),b=lighting.far_z;
        float d[]={-30,0,near_plane,.25f,2,a,a+(b-a)*.25f,a+(b-a)*.5f,
                   a+(b-a)*.75f,19.8f,b,21.f,125.f};
        for(unsigned x=0;x<13;x++)for(unsigned y=0;y<13;y++)for(unsigned z=0;z<13;z++){
            depths[0]=model[0].pos[2]=d[x];depths[1]=model[1].pos[2]=d[y];
            depths[2]=model[2].pos[2]=d[z];
            both();
        }
    }
    assert(wraps>1000);
    stress=1;vertex_limit=2048;wait_and_wrap();
    int single=1;
    const unsigned t[]={0,1,2};
    depths[0]=model[0].pos[2]=-3;depths[1]=model[1].pos[2]=11;
    memset(remap,0,sizeof remap);
    unsigned n=0;
    for(unsigned i=0;i<3000;i++)n=sheet_triangle(t,n,3,&single);
    submit(n);assert(!single&&full>1);
    printf("%u triangles tested in both directions (%u emitted). %u buffer wraps, %u index flushes at >=760.\n",
           cases/2,triangles,wraps,full);
    printf("Max area fraction error %.8g, visibility error %.8g, attribute error %.8g.\n",
           area_error,fog_error,attribute_error);
}
