"""Native cache helpers shared by isolated geometry timing and correctness checks."""
ALIASES='''typedef struct {uint16_t id,one_based;} RawLightIndex;
static inline unsigned lighting_source(RawLightIndex *recent,const Mesh *m,unsigned id,
                                       const PackedVertex *raw,unsigned next){
    unsigned n,c;
    __builtin_memcpy(&n,raw->n,4);
    __builtin_memcpy(&c,raw->light,4);
    unsigned key=((n^(c*193u))*2654435761u)>>23;
    RawLightIndex *slot=recent+key;
    if(slot->one_based){
        const PackedVertex *other=packed_at(m,slot->id);
        if(!__builtin_memcmp(other->n,raw->n,4)&&!__builtin_memcmp(other->light,raw->light,4))
            return slot->one_based-1;
    }
    *slot=(RawLightIndex){id,next+1};
    return next;
}
'''
REUSE='''            if(refs[j]!=j){
                __builtin_memcpy(stream[j].light,stream[refs[j]].light,12);
                continue;
            }
'''
