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
// The community Shade (mode 3) operates in HSL relative to the
// texture's own skin, using median lightness and chroma. Weight the
// 256 palette entries by base-level frequency; all mips share the result.
// Reference: eqoa-rust-client-vanilla render/recolor.rs and tattoo.rs.
typedef struct {float h,s,l,d;} SkinColor;
static SkinColor skin_hsl(unsigned c){
    float r=((c>>16)&255)/255.f,g=((c>>8)&255)/255.f,b=(c&255)/255.f;
    float mx=fmaxf(r,fmaxf(g,b)),mn=fminf(r,fminf(g,b)),d=mx-mn,l=(mx+mn)*.5f;
    float h=0,s=0;
    if(d>0){
        h=(mx==r?(g-b)/d+(g<b?6.f:0.f):mx==g?(b-r)/d+2.f:(r-g)/d+4.f)/6.f;
        s=d/(l>.5f?2.f-mx-mn:mx+mn);
    }
    return (SkinColor){h,s,l,d};
}
static float skin_turn(float h){return h-floorf(h+.5f);}
static SkinColor skin_palette(const unsigned *src,unsigned size){
    const unsigned char *indexes=(const unsigned char*)(src+256);
    unsigned counts[256]={0},luma[511]={0},chroma[256]={0},pixels=0;
    for(unsigned i=0;i<size;i++)counts[indexes[i]]++;
    float x=0,y=0,sat=0;
    for(unsigned i=0;i<256;i++)if(counts[i]&&(src[i]>>24)){
        SkinColor c=skin_hsl(src[i]);
        float angle=c.h*6.2831853f,w=c.s*counts[i];
        x+=cosf(angle)*w;y+=sinf(angle)*w;sat+=w;
        luma[(unsigned)(c.l*510+.5f)]+=counts[i];
        chroma[(unsigned)(c.d*255+.5f)]+=counts[i];
        pixels+=counts[i];
    }
    if(!pixels)return (SkinColor){0,0,.5f,0};
    unsigned l=0,d=0,lmid=pixels/2,dmid=pixels/2;
    while(l<510&&lmid>=luma[l])lmid-=luma[l++];
    while(d<255&&dmid>=chroma[d])dmid-=chroma[d++];
    return (SkinColor){(x||y)?atan2f(y,x)/6.2831853f:0,sat/pixels,l/510.f,d/255.f};
}
static unsigned shade_pixel(unsigned src,unsigned shade,SkinColor from){
    SkinColor p=skin_hsl(src);
    float delta=skin_turn(p.h-from.h),angle=fabsf(delta)*360.f;
    float grey=unit14(p.d/.06f),wc=grey*unit14((40-angle)/15),wl=grey*unit14((90-angle)/50);
    if(from.d<.08f&&p.d<.06f)wc=wl=1;
    if(wl<=0)return src;
    float h=p.h+wc*skin_turn(((shade>>16)&255)/256.f+delta*.25f-p.h);
    float s=unit14(p.s+wc*(((shade>>8)&255)/255.f+(p.s-from.s)/3.f-p.s));
    float m=fminf(.98f,fmaxf(.02f,from.l)),t=(shade&255)/255.f;
    float curve=p.l<=m?p.l*t/m:t+(p.l-m)*(1-t)/(1-m);
    float l=unit14(p.l+wl*(curve-p.l)),q=l<.5f?l*(1+s):l+s-l*s;
    unsigned out=src&0xff000000u;
    for(unsigned i=0;i<3;i++){
        float v=hue14(h+(1.f-(float)i)/3.f,2*l-q,q);
        out|=(unsigned)(255*unit14(v)+.5f)<<(16-8*i);
    }
    return out;
}
// The two barbarian patterns are read from the converted disc palettes.
// No separate art or per-frame processing. Xbox indices are Morton ordered.
#define BANDS_FACE 0xeb79b952u
#define CREST_FACE 0x0e9525f4u
#define CREST_BODY 0xefc0ff3eu
#define BARE_CHEST 0xeb71b584u
static unsigned own_woad(unsigned id){
    return id==BANDS_FACE?1:id==CREST_FACE||id==CREST_BODY?2:0;
}
static int barbarian_face(unsigned id){
    switch(id){
    case 3656123137u:case BANDS_FACE:case 4245122979u:case CREST_FACE:case CREST_BODY:
    case 686922440u:case 981422361u:case 1275922282u:case 1570422203u:case 0xc203bf55u:return 1;
    default:return 0;
    }
}
static unsigned curve_index(unsigned a){
    a=(a|(a<<4))&0x0f0f;a=(a|(a<<2))&0x3333;return (a|(a<<1))&0x5555;
}
// Optional Xbox cheek designs. Each row identifies a slot-7 base face and
// its four CHARFACE replacements. Textures other than these are left alone,
// even if a dye for the same material number is present on a different mesh.
// Only humans and erudites have separate cheeks. The other heads mirror UVs.
typedef struct {unsigned id[5];unsigned char x,y,w,h,paired;} Cheek;
static const Cheek *cheek_for(unsigned id){
    static const Cheek art[]={
        // Ordered by server race, male then female. Ogres use disc row 10.
        {{0x8d5c8bfdu,0x4a7ab44eu,0x5c086a9fu,0x6d9620f0u,0x7f23d741u},17,29,10,8,1},
        {{0x20698297u,0x765cfd7du,0x87eab3ceu,0x99786a1fu,0xab062070u},17,27,10,8,1},
        {{0x74732f1cu,0x74732f1cu,0x8600e56du,0x978e9bbeu,0xa91c520fu},31,29,16,8,0},
        {{0x603bd8f9u,0xf83d38bbu,0x09caef0cu,0x1b58a55du,0x2ce65baeu},31,28,16,8,0},
        {{0x72b8d550u,0x42fb8fd2u,0x54894623u,0x6616fc74u,0x77a4b2c5u},31,29,16,8,0},
        {{0x39c0fbf7u,0xec584121u,0xfde5f772u,0x0f73adc3u,0x21016414u},31,28,16,8,0},
        {{0x0697f292u,0x99b0bb43u,0xab3e7194u,0xbccc27e5u,0xce59de36u},40,32,12,6,0},
        {{0xbfb392f8u,0x63155b1au,0x74a3116bu,0x8630c7bcu,0x97be7e0du},38,27,14,8,0},
        {{0xa8fd055du,0x6f7e7049u,0x810c269au,0x9299dcebu,0xa427933cu},40,32,12,6,0},
        {{0x7ac38c52u,0xbdb14a50u,0xcf3f00a1u,0xe0ccb6f2u,0xf25a6d43u},38,27,14,8,0},
        {{0x68360825u,0x12a88832u,0x24363e83u,0x35c3f4d4u,0x4751ab25u},39,32,12,7,0},
        {{0xbd8d57ffu,0x7e6e1c81u,0x8ffbd2d2u,0xa1898923u,0xb3173f74u},39,32,12,7,0},
        // Race 6 has the original woad path below.
        {{0x7ceea940u,0x6d7eac68u,0x7f0c62b9u,0x909a190au,0xa227cf5bu},40,32,12,7,0},
        {{0x2c26b84du,0xbb6f8467u,0xccfd3ab8u,0xde8af109u,0xf018a75au},39,32,14,7,0},
        {{0x1aac8fecu,0xd4259b41u,0xe5b35192u,0xf74107e3u,0x08cebe34u},17,28,10,8,1},
        {{0xcfc9c405u,0x07d0b508u,0x195e6b59u,0x2aec21aau,0x3c79d7fbu},17,28,10,8,1},
        {{0x75d01bebu,0xfd04b372u,0x0e9269c3u,0x20202014u,0x31add665u},39,32,12,7,0},
        {{0x567bb902u,0xdafd61c1u,0xec8b1812u,0xfe18ce63u,0x0fa684b4u},39,33,12,7,0}
    };
    for(unsigned i=0;i<sizeof art/sizeof *art;i++)
        for(unsigned j=0;j<5;j++)if(art[i].id[j]==id)return art+i;
    return NULL;
}
static void cheek_upload(unsigned *dest,const unsigned *src,const Cheek *a,TextureInk ink){
    // Coverage from the outside of a cheek towards the nose. The first
    // design is two tapered strokes, the second a diamond above a V.
    static const char motifs[2][8][11]={
        {"0000000079","0000690297","0039950892","0299905960",
         "0999408900","2960009200","9700045000","5000010000"},
        {"3000220003","8700880078","9950220599","4992002994",
         "0799009970","0089799800","0007997000","0000660000"}
    };
    const char (*motif)[11]=motifs[((ink.first>>16)&255)-1];
    const unsigned char *pixels=(const unsigned char*)(src+256);
    unsigned palette[256];
    if(ink.second){
        SkinColor ref=skin_palette(src,4096);
        for(unsigned i=0;i<256;i++)palette[i]=shade_pixel(src[i],ink.second,ref);
    }else memcpy(palette,src,sizeof palette);
    // Expand once on upload. Never read back from the GPU's write-combined page.
    for(unsigned i=0;i<4096+1024+256;i++)dest[i]=palette[pixels[i]];
    unsigned char coverage[8][16];
    unsigned light=0;
    for(unsigned y=0;y<a->h;y++)for(unsigned x=0;x<a->w;x++){
        unsigned c=palette[pixels[curve_index(a->x+x)+2*curve_index(a->y+y)]];
        light+=((c>>16)&255)*3+((c>>8)&255)*6+(c&255);
        coverage[y][x]=(motif[(y*8+4)/a->h][(x*10+5)/a->w]-'0')*20;
    }
    // Select one pigment per face after shading. Leave enough of each
    // underlying texel for wrinkles and highlights to show through.
    unsigned pigment=light<950u*a->w*a->h?0xd4c79fu:0x10233du;
    unsigned offset=0;
    for(unsigned block=1;block<=4;block*=2){
        unsigned width=64/block;
        for(unsigned y=a->y/block;y*block<a->y+a->h;y++)
        for(unsigned x=a->x/block;x*block<a->x+a->w;x++){
            unsigned amount=0;
            for(unsigned iy=0;iy<block;iy++)for(unsigned ix=0;ix<block;ix++){
                unsigned u=x*block+ix-a->x,v=y*block+iy-a->y;
                if(u<a->w&&v<a->h)amount+=coverage[v][u];
            }
            amount=(amount+block*block/2)/(block*block);
            if(!amount)continue;
            for(unsigned side=0;side<=a->paired;side++){
                unsigned at=offset+curve_index(side?width-1-x:x)+2*curve_index(y);
                unsigned color=palette[pixels[at]],out=color&0xff000000;
                for(unsigned k=0;k<24;k+=8){
                    unsigned v=((color>>k)&255)*(256-amount)+((pigment>>k)&255)*amount;
                    out|=((v+128)>>8)<<k;
                }
                dest[at]=out;
            }
        }
        offset+=width*width;
    }
}
static int skin_texel(SkinColor c){
    return c.s>=.2f&&fabsf(skin_turn(c.h-.05f))<.1f&&c.l>.25f&&c.l<.9f;
}
// A compact fixed-point stencil of the estimated underlying skin and
// per-channel ink transmission. Only the centre 40 x 48 can contain woad.
typedef struct {unsigned char skin[3],ratio[3],flags;} WoadTexel;
typedef struct {WoadTexel texels[40*48];unsigned ready;} Woad;
static unsigned neighbours(const Woad *p,int x,int y,unsigned flag,int diagonal){
    unsigned n=0;
    for(int j=-1;j<=1;j++)for(int i=-1;i<=1;i++){
        if(!i&&!j)continue;
        if(i&&j&&!diagonal)continue;
        if((unsigned)(x+i)<40&&(unsigned)(y+j)<48&&(p->texels[(y+j)*40+x+i].flags&flag))n++;
    }
    return n;
}
static const Woad *get_woad(unsigned pattern){
    static Woad cache[2];
    if(!pattern||pattern>2)return NULL;
    Woad *p=&cache[pattern-1];
    if(p->ready)return p;
    unsigned raw[6400/4];
    Surface t={0};
    if(!actor_texture_swap(&t,pattern==1?BANDS_FACE:CREST_FACE)||t.width!=64||t.height!=64||
       !media_texture(MEDIA_ACTOR,&t,raw,sizeof raw))return NULL;
    const unsigned char *pixels=(const unsigned char*)(raw+256);
    unsigned rgb[3]={0},n=0;
    // 1 candidate, 2 retained, 4 pattern, 8 eye, 16 usable skin sample.
    for(unsigned i=0;i<40*48;i++){
        unsigned x=12+i%40,y=i/40;
        unsigned c=raw[pixels[curve_index(x)+2*curve_index(y)]];
        SkinColor h=skin_hsl(c);
        WoadTexel *a=p->texels+i;
        for(unsigned j=0;j<3;j++)a->skin[j]=c>>(8*j);
        a->flags=(x>=13&&h.s<.3f&&h.l>.15f&&h.l<.62f)?1:0;
        if(skin_texel(h))a->flags|=16;
        if(y>=18&&y<=30&&(h.l>.62f||h.l<.12f||(fabsf(skin_turn(h.h-.05f))>.15f&&h.s>.25f)))a->flags|=8;
        if(pattern==1?(x>=13&&x<=32&&y>=20&&y<=27):
           (x>=13&&x<=50&&(y<=17||(x>=15&&y>=20&&y<=28))))a->flags|=4;
    }
    for(unsigned i=0;i<40*48;i++)if((p->texels[i].flags&1)&&neighbours(p,i%40,i/40,1,0)>=2)p->texels[i].flags|=2;
    for(unsigned i=0;i<40*48;i++){
        WoadTexel *a=p->texels+i;
        if((a->flags&1)&&((a->flags&2)||neighbours(p,i%40,i/40,2,1)))a->flags|=4;
        if((a->flags&20)==16){
            for(unsigned j=0;j<3;j++)rgb[j]+=a->skin[j];
            n++;
        }
    }
    if(!n)return NULL;
    for(unsigned i=0;i<40*48;i++){
        WoadTexel *a=p->texels+i;
        if((a->flags&20)==16)continue;
        for(unsigned j=0;j<3;j++){a->ratio[j]=a->skin[j];a->skin[j]=rgb[j]/n;}
    }
    // A bounded four-neighbour diffusion, once per pattern per launch.
    for(unsigned sweep=0;sweep<36;sweep++)for(unsigned i=0;i<40*48;i++){
        WoadTexel *a=p->texels+i;
        if((a->flags&20)==16)continue;
        for(unsigned j=0;j<3;j++){
            unsigned sum=(i%40?a[-1].skin[j]:a->skin[j])+(i%40<39?a[1].skin[j]:a->skin[j])+
                (i>=40?a[-40].skin[j]:a->skin[j])+(i<40*47?a[40].skin[j]:a->skin[j]);
            a->skin[j]=(sum+2)>>2;
        }
    }
    memset(rgb,0,sizeof rgb);n=0;
    for(unsigned i=0;i<40*48;i++){
        WoadTexel *a=p->texels+i;
        if((a->flags&12)!=4)continue;
        for(unsigned j=0;j<3;j++){
            unsigned s=a->skin[j]?a->skin[j]:1;
            unsigned r=(a->ratio[j]*255+s/2)/s;
            a->ratio[j]=r>255?255:r;rgb[j]+=a->ratio[j];
        }
        n++;
    }
    if(!n)return NULL;
    for(unsigned i=0;i<40*48;i++)if((p->texels[i].flags&12)==12)
        for(unsigned j=0;j<3;j++)p->texels[i].ratio[j]=rgb[j]/n;
    p->ready=1;return p;
}
static void original_upload(unsigned *dest,const unsigned *src,const Surface *s,TextureInk ink){
    unsigned size=s->bytes-1024,base=s->width*s->height;
    if(ink.cloth==2){
        if(s->texture!=BARE_CHEST&&!barbarian_face(s->texture)){
            const Cheek *face=cheek_for(s->texture);
            if(face){cheek_upload(dest,src,face,ink);return;}
        }
        const unsigned char *pixels=(const unsigned char*)(src+256);
        const Woad *old=get_woad(own_woad(s->texture));
        const Woad *put=s->texture==BARE_CHEST?NULL:get_woad((ink.first>>16)&255);
        SkinColor ref={0};
        if(ink.second)ref=skin_palette(src,base);
        unsigned offset=0,width=s->width;
        for(unsigned level=0;level<s->mips&&width&&offset+width*width<=size;level++,width>>=1){
            for(unsigned y=0;y<width;y++)for(unsigned x=0;x<width;x++){
                unsigned at=offset+curve_index(x)+2*curve_index(y);
                unsigned c=src[pixels[at]];
                if(s->texture==BARE_CHEST){
                    unsigned u=x*128/width,v=y*128/width;
                    if(u<40||(u>=48&&u<64&&v>=40&&v<88))c&=0xffffff;
                }else{
                    unsigned n=64/width,area=n*n;
                    unsigned sx=x*n,sy=y*n;
                    unsigned cover=0,skin[3]={0},dark[3]={0};
                    if(sx+n>12&&sx<52&&sy<48)
                    for(unsigned iy=sy;iy<sy+n&&iy<48;iy++)
                    for(unsigned ix=sx;ix<sx+n&&ix<52;ix++)if(ix>=12){
                        unsigned i=iy*40+ix-12;
                        if(old&&(old->texels[i].flags&12)==4){
                            cover++;
                            for(unsigned j=0;j<3;j++)skin[j]+=old->texels[i].skin[j];
                        }
                        if(put&&(put->texels[i].flags&4))
                            for(unsigned j=0;j<3;j++)dark[j]+=255-put->texels[i].ratio[j];
                    }
                    if(cover){
                        unsigned out=c&0xff000000;
                        for(unsigned j=0;j<3;j++){
                            unsigned v=(c>>(8*j))&255;
                            out|=((v*(area-cover)+skin[j]+area/2)/area)<<(8*j);
                        }
                        c=out;
                    }
                    if(put&&(dark[0]|dark[1]|dark[2])&&skin_texel(skin_hsl(c))){
                        unsigned out=c&0xff000000;
                        for(unsigned j=0;j<3;j++){
                            unsigned v=(c>>(8*j))&255;
                            out|=(v-(v*dark[j]+127*area)/(255*area))<<(8*j);
                        }
                        c=out;
                    }
                    if(ink.second)c=shade_pixel(c,ink.second,ref);
                }
                dest[at]=c;
            }
            offset+=width*width;
        }
    }else{
        SkinColor from=skin_palette(src,base);
        for(unsigned i=0;i<256;i++)dest[i]=shade_pixel(src[i],ink.first,from);
        memcpy(dest+256,src+256,size);
    }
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
            unsigned mode=p->value>>24;
            if(mode==3||mode==4){
                if(s->bytes<1024||s->bytes>22784||s->width!=s->height||!s->width||
                   s->width>128||(s->width&(s->width-1)))continue;
                if(mode==4){
                    unsigned pattern=(p->value>>16)&255;
                    if(pattern>2)continue;
                    if(s->texture==BARE_CHEST){if(pattern)continue;}
                    else if(s->width!=64||s->layer||own_woad(s->texture)==pattern)continue;
                    else if(!barbarian_face(s->texture)&&
                            (s->bytes!=6400||s->mips!=3||!cheek_for(s->texture)))continue;
                    ink.second=ink.first;ink.first=p->value;ink.cloth=2;
                }else if(!s->layer){
                    if(ink.cloth==2)ink.second=p->value;
                    else ink.first=p->value;
                    memset(s->rgba,255,3);
                }
                continue;
            }
            if(!ink.first)ink.first=p->value;else ink.second=p->value;
            if(p->value>>24==8)memset(s->rgba,255,3);
        }
    }
    if(!s->bytes)apply_tone(s->rgba,ink);
    if(s->emissive[0]|s->emissive[1]|s->emissive[2])apply_tone(s->emissive,ink);
    return ink;
}
