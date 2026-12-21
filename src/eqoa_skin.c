/* Reconstructed scalar equivalents of selected linked SUPPORT routines.
   Row vectors, finite binary32 inputs. Build with FP contraction disabled. */
#include "eqoa_skin.h"
#include <math.h>

static const EqoaMatrix identity = {{{1,0,0,0},{0,1,0,0},{0,0,1,0},{0,0,0,1}}};

/* Transform at 0080e118 (uniform) and 0080e208 (per-axis). */
static EqoaMatrix transform(const EqoaPose *pose, const float *fix)
{
    const float *q=pose->value;
    float x=q[0]+q[0], y=q[1]+q[1], z=q[2]+q[2], w=q[3]+q[3];
    float xx=x*q[0], yy=y*q[1], zz=z*q[2];
    float xy=x*q[1], xz=x*q[2], yz=y*q[2];
    float wx=w*q[0], wy=w*q[1], wz=w*q[2];
    EqoaMatrix out = {{ {1-(yy+zz), xy+wz, xz-wy, 0},
                         {xy-wz, 1-(xx+zz), yz+wx, 0},
                         {xz+wy, yz-wx, 1-(xx+yy), 0},
                         {q[5], q[6], q[7], 1} }};
    for (int i=0; i<3; ++i) {
        float scale=fix ? q[4]*fix[i] : q[4];
        for (int j=0; j<3; ++j) out.m[i][j]*=scale;
    }
    return out;
}

/* VU0 vmulax, vmadday, vmaddaz, vmaddw at 0080c520. */
static EqoaMatrix multiply(const EqoaMatrix *a, const EqoaMatrix *b)
{
    EqoaMatrix out;
    for (int i=0; i<4; ++i) {
        for (int j=0; j<4; ++j) {
            float value=a->m[i][0]*b->m[0][j];
            for (int k=1; k<4; ++k) value+=a->m[i][k]*b->m[k][j];
            out.m[i][j]=value;
        }
    }
    return out;
}

static void swap_rows(EqoaMatrix *a, int i, int j)
{
    for (int k=0; k<4; ++k) {
        float temp=a->m[i][k];
        a->m[i][k]=a->m[j][k];
        a->m[j][k]=temp;
    }
}

/* 0080c788 inverts by elimination with partial pivoting, even for affine input. */
static int invert(EqoaMatrix a, EqoaMatrix *out)
{
    *out=identity;
    for (int i=0; i<4; ++i) {
        int pivot=i;
        for (int j=i+1; j<4; ++j)
            if (fabsf(a.m[j][i])>fabsf(a.m[pivot][i])) pivot=j;
        if (a.m[pivot][i]==0) return -1;
        swap_rows(&a,i,pivot);
        swap_rows(out,i,pivot);
        float inv=1.f/a.m[i][i];
        for (int j=0; j<4; ++j) {
            a.m[i][j]*=inv;
            out->m[i][j]*=inv;
        }
        for (int j=0; j<4; ++j) {
            if (j==i) continue;
            float factor=-a.m[j][i];
            for (int k=0; k<4; ++k) {
                a.m[j][k]+=factor*a.m[i][k];
                out->m[j][k]+=factor*out->m[i][k];
            }
        }
    }
    return 0;
}

/* 0080e750 ConvertTo. The scale path preserves the observed operation order. */
static EqoaPose decompose(const EqoaMatrix *a)
{
    const float (*m)[4]=a->m;
    float s=m[0][0]*m[0][0]+m[0][1]*m[0][1]+m[0][2]*m[0][2];
    float inv=1;
    if (s>0) {
        s*=1.f/sqrtf(s);
        inv=1.f/s;
    }
    EqoaPose pose={{0,0,0,0,s,m[3][0],m[3][1],m[3][2]}};
    float *q=pose.value;
    float trace=(m[0][0]+m[1][1]+m[2][2])*inv;
    if (trace>0) {
        float root=sqrtf(trace+1), f=0.5f/root;
        q[3]=root*0.5f;
        q[0]=(m[1][2]-m[2][1])*f*inv;
        q[1]=(m[2][0]-m[0][2])*f*inv;
        q[2]=(m[0][1]-m[1][0])*f*inv;
    } else {
        int i=m[0][0]<m[1][1] ? 1 : 0;
        if (m[i][i]<m[2][2]) i=2;
        int j=(i+1)%3, k=(j+1)%3;
        float root=sqrtf((m[i][i]-(m[j][j]+m[k][k]))*inv+1);
        float f=root==0 ? 0 : 0.5f/root;
        q[i]=root*0.5f;
        q[3]=(m[j][k]-m[k][j])*f*inv;
        q[j]=(m[i][j]+m[j][i])*f*inv;
        q[k]=(m[i][k]+m[k][i])*f*inv;
    }
    return pose;
}

static int valid(int i, int parent)
{
    return i==0 ? parent==-1 : parent>=0 && parent<i;
}

/* 00862358. Fail closed on singular input as a host-side guard. */
int eqoa_skin_bind(EqoaSkinNode *nodes, EqoaBone *bones, int count)
{
    if (!nodes || !bones || count<1 || count>EQOA_BONES) return -1;
    for (int i=0; i<count; ++i) {
        EqoaSkinNode *n=nodes+i;
        if (!valid(i,n->parent)) return -1;
        EqoaMatrix model=transform(&n->bind,0);
        if (invert(model,&n->inverse_bind)<0) return -1;
        if (i==0) bones[i].bind_local=n->bind;
        else {
            EqoaMatrix local=multiply(&model,&nodes[n->parent].inverse_bind);
            bones[i].bind_local=decompose(&local);
        }
    }
    return 0;
}

/* 00866100 / 008661a0 and the matrix portion of 00866478. */
int eqoa_skin_update(EqoaSkinNode *nodes, const EqoaBone *bones, int count)
{
    if (!nodes || !bones || count<1 || count>EQOA_BONES) return -1;
    for (int i=0; i<count; ++i) {
        EqoaSkinNode *n=nodes+i;
        if (!valid(i,n->parent)) return -1;
        EqoaMatrix local=transform(&bones[i].local,n->fix);
        n->model=multiply(&local,i ? &nodes[n->parent].model : &identity);
        n->blend=multiply(&n->inverse_bind,&n->model);
    }
    return 0;
}
