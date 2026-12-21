#include "renderer.hpp"
#include "render_profile.hpp"
#include "gs_math.hpp"
#include "renderer_fast.hpp"
#include "startup_textures.hpp"
#include <algorithm>
#include <cmath>
#include <type_traits>
#ifdef EQOA_RENDER_TRACE
#include <cstdio>
#endif
namespace eqoa_frontend {
namespace {
void shade(std::uint32_t& d,gs_math::Rgba8 texture,gs_math::Rgba8 vertex,unsigned blend,int x,int y,bool dither){
    const auto source=renderer_fast::modulate(texture,vertex);
    const int value=renderer_fast::dither(x,y,dither);
    if(blend==0)renderer_fast::shade<false>(d,source,value);
    else renderer_fast::shade<true>(d,source,value);
}
unsigned alpha(float x){return static_cast<unsigned>(std::max(0.0f,std::min(255.0f,x)));}
}
void Renderer::clear(std::uint32_t c){render_profile::Scope measured(render_profile::Part::Clear);for(unsigned y=0;y<height;++y)std::fill(pixels+y*stride,pixels+y*stride+width,c);}
void Renderer::blit(std::uint32_t hash,float x,float y,int sx,int sy,int sw,int sh,float opacity,unsigned flags,int dw,int dh,unsigned blend){render_profile::Scope measured(render_profile::Part::Texture);
    ++commands; const auto* t=assets::texture(hash);if(!t)t=assets::startup_texture(hash);if(!t){
#ifdef EQOA_RENDER_TRACE
        std::fprintf(stderr,"missing texture %08x\n",hash);
#endif
        ++missing;return;}
    if(!dw)dw=sw;
    if(!dh)dh=sh;
    if(sw<=0||sh<=0||dw<=0||dh<=0)return;
    if(blend!=0&&blend!=3){++missing;return;}
    const auto vertex=gs_math::vertex_rgba({1,1,1,opacity},{255,255,255,255},blend);
    // Recovered +0.5/viewport/VU-FTOI4 projection under host binary32. Fixed4
    // coverage and4-bit bilinear filtering are explicit; VU/STQ precision is
    // still a reference-model boundary, not a claim of observed PS2 parity.
    const auto ax=gs_math::host_binary32_axis(x,float(dw),false,sx,sw,(flags&1)!=0);
    const auto ay=gs_math::host_binary32_axis(y,float(dh),true,sy,sh,(flags&2)!=0);
    if(!ax.valid||!ay.valid){++missing;return;}
    const int x0=std::max(0,ax.first),x1=std::min(int(width),ax.last);
    const int y0=std::max(0,ay.first),y1=std::min(int(height),ay.last);
    if(width>640){++missing;return;}
    struct SampleX {int first,second;std::uint8_t fraction;};SampleX columns[640];
    bool integral_x=true;
    for(int xx=x0;xx<x1;++xx){
        const auto p=gs_math::linear_footprint(gs_math::affine_texel16(ax,xx),0);
        columns[xx]={gs_math::repeat_index(p.x0,t->width),gs_math::repeat_index(p.x0+1,t->width),p.fx};
        integral_x=integral_x&&p.fx==0;
    }
    // Filtering must precede modulation: only unfiltered indexed samples use
    // this precomputed palette. The filtered path retains that original order.
    gs_math::Rgba8 modulated[256];
    const unsigned palette_count=std::min(256u,unsigned(t->palette_count));
    for(unsigned i=0;i<palette_count;++i){const auto* p=t->palette_rgba+i*4;modulated[i]=renderer_fast::modulate({p[0],p[1],p[2],p[3]},vertex);}
    auto texel=[&](int u,int v){
        const unsigned i=t->indices[v*t->stride+u];
        if(i>=t->palette_count){++missing;return gs_math::Rgba8{0,0,0,0};}
        const auto*p=t->palette_rgba+i*4;return gs_math::Rgba8{p[0],p[1],p[2],p[3]};
    };
    auto draw=[&](auto blend_tag){
    constexpr bool do_blend=decltype(blend_tag)::value;
    for(int yy=y0;yy<y1;++yy){
        const auto p=gs_math::linear_footprint(0,gs_math::affine_texel16(ay,yy));
        const int v0=gs_math::repeat_index(p.y0,t->height),v1=gs_math::repeat_index(p.y0+1,t->height);
        auto* destination=pixels+yy*stride;
        const auto* dither_row=renderer_fast::dither_table[(flags&4)?0:1]+(unsigned(yy)&3)*4;
        if(integral_x&&p.fy==0){
            const auto* row=t->indices+v0*t->stride;
            for(int xx=x0;xx<x1;++xx){
                const unsigned index=row[columns[xx].first];
                gs_math::Rgba8 sample{0,0,0,0};
                if(index<palette_count)sample=modulated[index];else ++missing;
                renderer_fast::shade<do_blend>(destination[xx],sample,dither_row[unsigned(xx)&3]);
            }
            continue;
        }
        for(int xx=x0;xx<x1;++xx){
            const auto c=columns[xx];auto sample=texel(c.first,v0);
            if(c.fraction||p.fy)sample=renderer_fast::bilinear(sample,texel(c.second,v0),texel(c.first,v1),texel(c.second,v1),c.fraction,p.fy);
            renderer_fast::shade<do_blend>(destination[xx],renderer_fast::modulate(sample,vertex),dither_row[unsigned(xx)&3]);
        }
    }
    };
    if(blend==0)draw(std::false_type{});else draw(std::true_type{});
}
void Renderer::ui(unsigned id,int x,int y,float opacity,unsigned flags,int w,int h){
    const auto* s=assets::ui_sprite(id);
    blit(s->texture_hash,float(x),float(y),s->src_x,s->src_y,s->width,s->height,opacity,flags,w,h);
}
int Renderer::text_width(const char* s)const{render_profile::Scope measured(render_profile::Part::TextMeasure);int w=0;for(;*s;++s){auto* g=assets::glyph(static_cast<unsigned char>(*s));if(g)w+=g->advance;}return w;}
void Renderer::text(const char* s,int x,int y,std::uint32_t rgb,float opacity,bool shadow){render_profile::Scope measured(render_profile::Part::TextDraw);
    if(shadow)text(s,x+2,y+2,0,opacity,false);
    ++commands;
    const unsigned r=(rgb>>16)&255,g=(rgb>>8)&255,b=rgb&255;
    const auto vertex=gs_math::vertex_rgba({r/255.0f,g/255.0f,b/255.0f,opacity},{255,255,255,255},3);
    const auto* pal=assets::font_palette_rgba();
    gs_math::Rgba8 modulated[256];
    const unsigned palette_count=std::min(256u,unsigned(assets::font_palette_count()));
    for(unsigned i=0;i<palette_count;++i){const auto* p=pal+4*i;modulated[i]=renderer_fast::modulate({p[0],p[1],p[2],p[3]},vertex);}
    for(;*s;++s){
        const auto* gl=assets::glyph(static_cast<unsigned char>(*s));if(!gl){
#ifdef EQOA_RENDER_TRACE
            std::fprintf(stderr,"missing glyph %02x\n",unsigned(static_cast<unsigned char>(*s)));
#endif
            ++missing;continue;}
        // Integer font quads use the same +0.5 projection. Every covered sample
        // lands on a texel center; the packed glyph cache needs no neighbors.
        for(int yy=0;yy<gl->height;++yy){if(y+1+yy<0||y+1+yy>=int(height))continue;
            for(int xx=0;xx<gl->width;++xx){if(x+1+xx<0||x+1+xx>=int(width))continue;
                const auto i=gl->indices[yy*gl->stride+xx];
                if(i>=palette_count){++missing;continue;}
                renderer_fast::shade<true>(pixels[(y+1+yy)*stride+x+1+xx],modulated[i],renderer_fast::dither(x+1+xx,y+1+yy,false));
            }
        }x+=gl->advance;
    }
}
void Renderer::xbox_button(char c,int x,int y,float opacity){render_profile::Scope measured(render_profile::Part::Button);
    ++commands;
    ++x;++y; // same covered-pixel anchor as the source footer glyph quads
    // Small authored original-Xbox-style colored round key; intentionally limited
    // to the two mapped buttons used by these recovered Options footers.
    const unsigned base=c=='A'?0x58b83fu:0xdc4538u;
    const auto vertex=gs_math::vertex_rgba({1,1,1,opacity},{255,255,255,255},3);
    for(int yy=0;yy<15;++yy)for(int xx=0;xx<15;++xx){
        const int dx=xx-7,dy=yy-7,d=dx*dx+dy*dy;if(d>49)continue;
        if(x+xx<0||y+yy<0||x+xx>=int(width)||y+yy>=int(height))continue;
        const float f=d>36?0.30f:(yy<5?1.12f:0.83f);
        shade(pixels[(y+yy)*stride+x+xx],{std::uint8_t(alpha(((base>>16)&255)*f)),std::uint8_t(alpha(((base>>8)&255)*f)),std::uint8_t(alpha((base&255)*f)),255},vertex,3,x+xx,y+yy,true);
    }
    const unsigned char a[7]={14,17,17,31,17,17,17},b[7]={30,17,17,30,17,17,30};
    const auto* rows=c=='A'?a:b;
    for(int yy=0;yy<7;++yy)for(int xx=0;xx<5;++xx)if(rows[yy]&(1u<<(4-xx))){
        int px=x+5+xx,py=y+4+yy;if(px>=0&&py>=0&&px<int(width)&&py<int(height))shade(pixels[py*stride+px],{240,240,230,255},vertex,3,px,py,true);
    }
}
void Renderer::fade(float opacity){render_profile::Scope measured(render_profile::Part::Fade);
    // SETUP0x404710 draws only for positive currentalpha. Its strip corners are
    // (0,height),(0,-1),(width+1,height),(width+1,-1).
    if(!(opacity>0))return;
    ++commands;
    const auto ax=gs_math::host_binary32_axis(0,float(width+1),false,0,1,false);
    const auto ay=gs_math::host_binary32_axis(-1,float(height+1),true,0,1,false);
    if(!ax.valid||!ay.valid){++missing;return;}
    const gs_math::Rgba8 color{0,0,0,gs_math::solid_black_alpha(opacity)};
    std::uint8_t channel[8][256];
    for(int d=-4;d<=3;++d)for(unsigned value=0;value<256;++value)
        channel[d+4][value]=renderer_fast::quantize(renderer_fast::blend_channel(0,int(value),color.a),d);
    const std::uint32_t alpha_bits=std::uint32_t(color.a&128)<<24;
    for(int y=std::max(0,ay.first);y<std::min(int(height),ay.last);++y){
        for(int x=std::max(0,ax.first);x<std::min(int(width),ax.last);++x){
            auto&d=pixels[y*stride+x];const auto* lookup=channel[renderer_fast::dither(x,y,true)+4];
            d=alpha_bits|(std::uint32_t(lookup[std::uint8_t(d>>16)])<<16)|(std::uint32_t(lookup[std::uint8_t(d>>8)])<<8)|lookup[std::uint8_t(d)];
        }
    }
}
void Renderer::solid_rectangle(int left,int top,int right,int bottom,gs_math::RgbaF rgba,unsigned blend,bool dither){render_profile::Scope measured(render_profile::Part::Rectangle);
    ++commands;
    if(left==right||top==bottom)return;
    if(left<-1024||top<-1024||right>2047||bottom>2047||right<left||bottom<top||
       (blend!=0&&blend!=3)||!(rgba.r>=0&&rgba.r<=1&&rgba.g>=0&&rgba.g<=1&&rgba.b>=0&&rgba.b<=1&&rgba.a>=0&&rgba.a<=1)){
        ++missing;return;
    }
    const auto ax=gs_math::host_binary32_axis(float(left),float(right-left),false,0,1,false);
    const auto ay=gs_math::host_binary32_axis(float(top),float(bottom-top),true,0,1,false);
    if(!ax.valid||!ay.valid){++missing;return;}
    const auto source=gs_math::solid_rgba(rgba,blend);
    for(int y=std::max(0,ay.first);y<std::min(int(height),ay.last);++y)
        for(int x=std::max(0,ax.first);x<std::min(int(width),ax.last);++x){
            auto& destination=pixels[y*stride+x];
            const gs_math::Rgba8 old{std::uint8_t(destination>>16),std::uint8_t(destination>>8),std::uint8_t(destination),std::uint8_t(destination>>24)};
            const auto fragment=gs_math::shade_fragment(source,old,blend,x,y,dither);
            if(fragment.write){const auto c=fragment.color;destination=(std::uint32_t(c.a)<<24)|(std::uint32_t(c.r)<<16)|(std::uint32_t(c.g)<<8)|c.b;}
        }
}
}
