#pragma once
// Two triangles can walk their shared edge in opposite directions. Round
// the intersection and all attributes just once in a consistent direction.
// Start at the nearer endpoint to keep the interpolation factor <= 1/2.
// A tie starts on the visible side. Call only for a crossing.
static inline Vertex near_edge(const Vertex *a,float za,const Vertex *b,float zb,float plane){
    const float da=__builtin_fabsf(za-plane),db=__builtin_fabsf(zb-plane);
    if(da>db||(da==db&&za<zb)){
        const Vertex *tmp=a;a=b;b=tmp;
        float z=za;za=zb;zb=z;
    }
    if(za==plane)return *a;
    const float t=(plane-za)/(zb-za);
    Vertex out;
    for(unsigned i=0;i<3;++i)out.pos[i]=a->pos[i]+(b->pos[i]-a->pos[i])*t;
    for(unsigned i=0;i<4;++i)out.normal[i]=a->normal[i]+(b->normal[i]-a->normal[i])*t;
    for(unsigned i=0;i<2;++i)out.texcoord[i]=a->texcoord[i]+(b->texcoord[i]-a->texcoord[i])*t;
    return out;
}
