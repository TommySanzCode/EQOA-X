// Applies to actor P8 uploads only. Every variant has its own resident
// entry so another character can use a different dye in the same frame.
#include "cloth_bits.inc"
typedef struct {unsigned first,second,cloth;} TextureInk;
static float unit14(float v){return v>1?1:v<0?0:v;}
static float hue14(float t,float p,float q){
    t-=floorf(t);
    return t<1.f/6?p+(q-p)*6*t:t<.5f?q:t<2.f/3?p+(q-p)*(2.f/3-t)*6:p;
}
// Numeric layout from render::recolor. Preserve coverage and original
// luminance detail. Tone offsets hue, while Dye supplies a new hue.
static unsigned style_rgb(unsigned src,unsigned value){
    unsigned op=value>>24;
    if(op!=1&&op!=2&&op!=8)return src;
    float r=((src>>16)&255)/255.f,g=((src>>8)&255)/255.f,b=(src&255)/255.f;
    float hi=fmaxf(r,fmaxf(g,b)),lo=fminf(r,fminf(g,b)),d=hi-lo;
    float l=(hi+lo)*.5f,h=((value>>16)&255)/256.f,s=((value>>8)&255)/255.f;
    if(op==2){
        if(d>0){
            float angle=hi==r?(g-b)/d+(g<b?6.f:0.f):hi==g?(b-r)/d+2.f:(r-g)/d+4.f;
            h+=angle/6.f;
            s=unit14((l>.5f?d/(2-hi-lo):d/(hi+lo))*((value>>8)&255)/128.f);
        }else s=0;
    }
    l=unit14(l*(value&255)/128.f);
    float q=l<.5f?l*(1+s):l+s-l*s,p=2*l-q;
    unsigned out=src&0xff000000;
    for(unsigned i=0;i<3;i++){
        float v=hue14(h+(1.f-(float)i)/3.f,p,q);
        out|=(unsigned)(255*unit14(v)+.5f)<<(16-8*i);
    }
    return out;
}
static unsigned pet_rgb(unsigned source,unsigned color){
    unsigned result=source&0xff000000;
    for(unsigned k=0;k<3;k++){
        unsigned shift=16-8*k,part=(source>>shift)&255;
        unsigned multiplier=255-((255-((color>>(shift+8))&255))*(color&255)+127)/255;
        result|=((part*multiplier+127)/255)<<shift;
    }
    return result;
}
static void paint_mixed(unsigned *dest,const unsigned *src,unsigned pixels,const unsigned char *mask,TextureInk ink){
    unsigned pal[2][256];
    for(unsigned i=0;i<256;i++){
        pal[0][i]=pet_rgb(src[i],ink.second);
        pal[1][i]=pet_rgb(src[i],ink.first);
    }
    const unsigned char *indices=(const unsigned char *)(src+256);
    for(unsigned i=0;i<pixels;i++)dest[i]=pal[(mask[i>>3]>>(i&7))&1][indices[i]];
}
static void apply_tone(unsigned char *color,TextureInk ink){
    unsigned rgb=(color[0]<<16)|(color[1]<<8)|color[2];
    rgb=style_rgb(style_rgb(rgb,ink.first),ink.second);
    color[0]=rgb>>16;color[1]=rgb>>8;color[2]=rgb;
}
static unsigned select_parts(const BodyStyle *style,unsigned material,int *split){
    unsigned mask=0;
    *split=0;
    if(!style||material>=32)return 0;
    for(unsigned i=0;i<style->count;i++)if(style->part[i].entries&(1u<<material)){
        mask|=1u<<i;
        if(style->part[i].rects)*split=1;
    }
    return mask;
}
static unsigned uv_parts(const BodyStyle *style,unsigned mask,const Mesh *m,const Surface *s,const uint16_t *t){
    float u=0,v=0;
    for(unsigned n=0;n<3;n++){
        if(t[n]>=m->vertices)return 0;
        const float *a=packed_at(m,t[n])->uv,*b=s->uv;
        u+=(a[0]*b[0]+a[1]*b[2]+b[4])/3.f;
        v+=(a[0]*b[1]+a[1]*b[3]+b[5])/3.f;
    }
    u=(u-floorf(u))*255;v=(v-floorf(v))*255;
    for(unsigned i=0;i<style->count;i++){
        const StylePart *p=style->part+i;
        if(!p->rects||!(mask&(1u<<i)))continue;
        mask&=~(1u<<i);
        for(unsigned j=0;j<p->rects;j++){
            const uint8_t *r=p->rect[j];
            if(u>=r[0]&&u<=r[2]&&v>=r[1]&&v<=r[3]){mask|=1u<<i;break;}
        }
    }
    return mask;
}
// Stable counting sort for regions sharing a material. Never mutate the
// shared mesh or replay a triangle in two overlapping UV rectangles.
#define STYLE_INDICES 24576
static uint16_t style_indices[STYLE_INDICES];
static unsigned style_counts[256],style_keys[256];
static uint8_t style_masks[STYLE_INDICES/3];
static unsigned split_parts(const BodyStyle *style,unsigned bits,const Mesh *m,const Surface *s,const uint16_t *in){
    unsigned offsets[256],groups=0,total=0;
    memset(style_counts,0,sizeof style_counts);
    for(unsigned j=0;j+2<s->indices;j+=3){
        unsigned key=uv_parts(style,bits,m,s,in+j);
        if(!style_counts[key])style_keys[groups++]=key;
        style_counts[key]+=3;style_masks[j/3]=key;
    }
    for(unsigned n=0;n<groups;n++){
        unsigned key=style_keys[n];offsets[key]=total;total+=style_counts[key];
    }
    for(unsigned j=0;j+2<s->indices;j+=3){
        unsigned key=style_masks[j/3];memcpy(style_indices+offsets[key],in+j,6);offsets[key]+=3;
    }
    return groups;
}
static TextureInk style_surface(const BodyStyle *style,unsigned bits,Surface *s){
    TextureInk ink={0};
    for(unsigned i=0;i<style->count;i++)if(bits&(1u<<i)){
        const StylePart *p=style->part+i;
        if(p->kind==3){
            if(!s->layer&&actor_texture_swap(s,p->value))ink=(TextureInk){0};
        }else if(p->value){
            if(!ink.first)ink.first=p->value;else ink.second=p->value;
            if(p->value>>24==8)memset(s->rgba,255,3);
        }
    }
    if(!s->bytes)apply_tone(s->rgba,ink);
    if(s->emissive[0]|s->emissive[1]|s->emissive[2])apply_tone(s->emissive,ink);
    return ink;
}
