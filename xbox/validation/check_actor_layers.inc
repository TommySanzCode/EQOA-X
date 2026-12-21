// A skinned base, an undressed pass and a trimmed pass can all address
// the same palette. Observe the actual words emitted across the transitions.
static void verify_actor_layers(void){
    const Surface base={.indices=3,.width=128,.height=64,.mips=4,.bytes=12288};
    Surface other,temp;
#define EXCLUDE(field,value) do{other=base;other.field=value; \
    assert(actor_texture_pass(&other,&other,0,64,&temp)==&other);}while(0)
    EXCLUDE(indices,0);EXCLUDE(bytes,0);EXCLUDE(mips,1);EXCLUDE(alpha,1);
    EXCLUDE(blend,1);EXCLUDE(layer,1);EXCLUDE(wrap,3);EXCLUDE(flags,1);
    EXCLUDE(scroll[0],.002f);EXCLUDE(scroll[1],-.02f);
#undef EXCLUDE
    assert(actor_texture_pass(&base,&base,1,5,&temp)==&base);
    assert(actor_texture_pass(&base,&base,0,65,&temp)==&base);
    for(unsigned k=0;k<=255;k++){
        other=base;
        other.flags=k;
        if(k<=64||k>128)assert(texture_filter(MEDIA_ACTOR,&other,4)==0x02062000u);
        other.indices=0; // Sprites do not reference indexed mesh triangles.
        assert(texture_filter(MEDIA_ACTOR,&other,4)==0x02062000u);
    }
    other=base;other.alpha=1;
    assert(actor_texture_pass(&base,&other,0,64,&other)==&other&&!other.flags);
    other=base;other.mips=1;
    assert(actor_texture_pass(&base,&other,0,64,&other)==&other&&!other.flags);
    other=base;other.bytes=0;
    assert(actor_texture_pass(&base,&other,0,64,&other)==&other&&!other.flags);
    struct {unsigned palette,address,format,wrap,valid,filter;} bound={0};
    for(unsigned k=0;k<=128;k++){
        unsigned q=k<=64?k:128-k;
        const Surface *s=actor_texture_pass(&base,&base,0,q,&temp);
        assert(!base.flags&&s->mips==base.mips);
        if(q)assert(s==&temp&&s->flags==64+q);
        else assert(s==&base);
        for(unsigned j=0;j<2;j++){
            unsigned kind=MEDIA_ACTOR;
            int trim=0;
            if(j){
                other=base;
                other.texture=42;
                s=actor_texture_pass(&base,&other,0,q,&other);
                assert(s==&other&&s->texture==42);
            }
            #include "material.inc"
            unsigned expected=0x02062000u|((8192u-8*q)&0x1fff);
            if(!j)verify(p,128,expected,128u<<16|64u,0x010101);
            else assert(p==commands);
            assert(bound.filter==expected);
            bound.valid=1;
            assert(texture_filter(MEDIA_WORLD,s,4)==0x02062000u);
            assert(texture_filter(MEDIA_SKY,s,4)==0x02062000u);
            assert(texture_filter(MEDIA_UI,s,4)==0x02062000u);
            assert(texture_filter(MEDIA_ACTOR,s,1)==0x02022000u);
        }
    }
    puts("Verified 256 actor flag values, 129 filter changes, costume replacement and exclusions.");
}
