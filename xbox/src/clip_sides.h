#pragma once
// Rigid meshes crossing the eye already need a CPU depth pass. Reject
// triangles strictly outside the same side plane before binding textures,
// generating near-plane intersections or sending any of their vertices.
// Use homogeneous planes. Division would reverse the test behind the eye.
typedef float SideDistances __attribute__((vector_size(16)));
typedef struct { SideDistances row[4]; } ClipSides;
static inline void set_clip_sides(ClipSides *out,const float *combined){
    // The 448-line viewport can draw into a 480-line target. Leave the
    // full 240/224 height plus four pixels, and .25 for cancellation at
    // large coordinates or a near-plane intersection.
    for(unsigned k=0;k<4;k++){
        const float *m=combined+4*k;
        float guard=k==3?.25f:0;
        float w=1.016f*m[3]+guard,h=1.09f*m[3]+guard;
        out->row[k]=(SideDistances){w+m[0],w-m[0],h+m[1],h-m[1]};
    }
}
static inline unsigned clip_sides(const ClipSides *planes,const float *point){
    const SideDistances *m=planes->row;
    SideDistances q=m[0]*point[0]+m[1]*point[1]+m[2]*point[2]+m[3];
#if defined(__SSE__)
    return (unsigned)__builtin_ia32_movmskps(q);
#else
    return (q[0]<0)|((q[1]<0)<<1)|((q[2]<0)<<2)|((q[3]<0)<<3);
#endif
}

// For uncut meshes, reject a whole material only if the support corner
// nearest the inside of one guarded plane is still outside it.
typedef struct { float low[3],high[3]; } PassBox;
static inline int pass_outside(const ClipSides *planes,const PassBox *b){
#if defined(__SSE__)
    SideDistances q=planes->row[3];
    for(unsigned k=0;k<3;k++){
        SideDistances v=planes->row[k];
        q+=__builtin_ia32_maxps(v*b->low[k],v*b->high[k]);
    }
    return __builtin_ia32_movmskps(q)!=0;
#else
    for(unsigned i=0;i<4;i++){
        float q=planes->row[3][i];
        for(unsigned k=0;k<3;k++){
            float v=planes->row[k][i];
            q+=v*(v<0?b->low[k]:b->high[k]);
        }
        if(q<0)return 1;
    }
    return 0;
#endif
}

// Only a run completely beyond the last fogged plane can be dropped.
// Use camera space exactly as in the field shader. Keep two units for
// boundaries and rounding and leave runs straddling the plane intact.
static inline int run_outside(const ClipSides *sides,const PassBox *box,const float *view,float fog){
    if(pass_outside(sides,box))return 1;
    if(fog>0){
        float z=view[14];
        for(unsigned k=0;k<3;k++){
            float dir=view[k*4+2];
            z+=dir*(dir<0?box->high[k]:box->low[k]);
        }
        if(z>fog+2.f)return 1;
    }
    return 0;
}
