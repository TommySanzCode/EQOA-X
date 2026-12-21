// Reuse the actual binding block each time. A matching texture address
// must not mask a filter change, including the return to zero correction.
static void verify_near_layers(void){
    Surface base={.indices=3,.width=128,.height=64,.mips=4,.bytes=12288};
    unsigned count=sizeof near_texture_ids/sizeof *near_texture_ids;
    assert(count==940);
    for(unsigned k=0;k<count;k++){
        if(k)assert(near_texture_ids[k-1]<near_texture_ids[k]);
        base.texture=near_texture_ids[k];
        assert(near_texture_eligible(&base));
    }
    Surface other=base;
#define EXCLUDE(field,value) other=base;other.field=value;assert(!near_texture_eligible(&other))
    EXCLUDE(indices,0);EXCLUDE(bytes,0);EXCLUDE(mips,1);EXCLUDE(alpha,1);
    EXCLUDE(blend,4);EXCLUDE(wrap,3);EXCLUDE(layer,1);EXCLUDE(scroll[0],.001f);
    EXCLUDE(scroll[1],-.001f);EXCLUDE(texture,0);EXCLUDE(flags,1);
#undef EXCLUDE
    assert(!near_texture_steps(0)&&!near_texture_steps(-1));
    assert(!near_texture_steps(79.4789f)&&!near_texture_steps(1e9f));
    assert(near_texture_steps(.1f)==64);
    unsigned prev=64;
    for(unsigned frame=0;frame<=900;frame++){
        const float z=.1f+frame*.1f;
        unsigned q=near_texture_steps(z);
        assert(q<=prev&&q+1>=prev);
        if(q)assert(z+.0625f<79.4789f);
        prev=q;
    }
    assert(!prev);
    struct {unsigned palette,address,format,wrap,valid,filter;} bound={0};
    assert(near_texture_pass(&base,32,~0u,32,&other)==&base);
    assert(near_texture_pass(&base,2,3,32,&other)==&base);
    for(unsigned k=0;k<=128;k++){
        unsigned q=k<=64?k:128-k;
        const Surface *s=near_texture_pass(&base,31,0x80000000u,q,&other);
        assert(!base.flags&&s->mips==base.mips);
        if(q)assert(s==&other&&s->flags==128+q);
        else assert(s==&base);
        for(unsigned j=0;j<2;j++){
            unsigned kind=MEDIA_WORLD;
            int trim=0;
            #include "material.inc"
            unsigned expected=0x02062000u|((8192u-8*q)&0x1fff);
            if(!j)verify(p,128,expected,128u<<16|64u,0x010101);
            else assert(p==commands);
            assert(bound.filter==expected);
            bound.valid=1;
            assert(texture_filter(MEDIA_ACTOR,s,4)==0x02062000u);
            assert(texture_filter(MEDIA_SKY,s,4)==0x02062000u);
            assert(texture_filter(MEDIA_WORLD,s,1)==0x02022000u);
        }
    }
    puts("Verified 940 IDs, 901 depths, 129 forward and reverse changes and repeated sampler state.");
}
