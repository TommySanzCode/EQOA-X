// Bind one P8 image with a per-outfit palette. The packed indices and
// coverage come from the actor compiler. Keep live palettes until the NV2A
// finishes the frame, even if a later actor has different colours.
#define DYE_SLOTS 96
typedef struct {const FabricTrim *fabric;unsigned base,trim,mask;} Swatch;
static unsigned *inks,swatches;
static Swatch swatch[DYE_SLOTS];
static unsigned brightest(unsigned r,unsigned g,unsigned b){
    unsigned hi=r>g?r:g;return hi>b?hi:b;
}
static unsigned *wardrobe_palette(const FabricTrim *f,const CostumeLayer *paint){
    unsigned base,trim;
    memcpy(&base,paint->color,4);memcpy(&trim,paint->trim,4);
    for(unsigned i=0;i<swatches;i++){
        Swatch *s=swatch+i;
        if(s->fabric==f&&s->base==base&&s->trim==trim&&s->mask==paint->dye)return inks+256*i;
    }
    if(swatches>=DYE_SLOTS){video_wait();swatches=0;bound.valid=0;}
    unsigned *dest=inks+swatches*256;
    swatch[swatches++]=(Swatch){f,base,trim,paint->dye};
    const unsigned char *t=paint->trim;
    unsigned hi=brightest(t[0],t[1],t[2]);
    unsigned lo=255-brightest(255-t[0],255-t[1],255-t[2]);
    float sat=hi?(hi-lo)/(float)hi:0;
    float scale=hi?(sat+(1-sat)*hi/255.f)/hi:0;
    for(unsigned i=0;i<256;i++){
        unsigned o=f->palette[i],w=f->mask[i],result=o&0xff000000;
        if(paint->dye==2){dest[i]=0xffffffu|((w*(o>>24)+127)/255)<<24;continue;}
        unsigned v=brightest((o>>16)&255,(o>>8)&255,o&255);
        for(int k=0;k<3;k++){
            unsigned shift=16-8*k;
            unsigned body=((((o>>shift)&255)*paint->color[k])+127)/255;
            unsigned edge=(unsigned)(v*scale*t[k]+.5f);
            unsigned mixed=(body*(255-w)+edge*w+127)/255;
            result|=(mixed>255?255:mixed)<<shift;
        }
        dest[i]=result;
    }
    __asm__ __volatile__("sfence" ::: "memory");
    return dest;
}
