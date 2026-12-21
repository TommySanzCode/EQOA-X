#pragma once
// Opaque geometry uses a three-component colour with implicit alpha 1.
// No float is quantized. An effect that varies alpha uses all nine floats.
typedef struct LitVertex {float pos[3],light[3],uv[2];} LitVertex;
_Static_assert(sizeof(LitVertex)==32&&sizeof(Vertex)==36,"NV2A vertex stride");
static inline void store_lit(LitVertex *dest,const Vertex *v){
    __builtin_memcpy(dest,v,24);
    __builtin_memcpy(dest->uv,v->texcoord,8);
}
// Keep the first four full-size HUD vertices separate even in a bank of
// 32-byte vertices. Round up on stride changes to avoid a partial overwrite.
static inline unsigned stream_index(unsigned bytes,unsigned stride){
    return (bytes+stride-1)/stride;
}
static inline unsigned stream_first(unsigned stride){
    return stream_index(4*sizeof(Vertex),stride);
}
