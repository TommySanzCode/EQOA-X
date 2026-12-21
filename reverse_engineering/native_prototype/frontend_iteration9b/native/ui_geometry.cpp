#include "ui_geometry.hpp"
#include "../assets/assets.hpp"
namespace eqoa_frontend { namespace ui_geometry {
namespace {
const assets::UiSprite* usable(std::uint32_t id) {
    const auto* s=assets::ui_sprite(id);
    return s->width>0 && s->height>0 ? s : nullptr;
}
bool good(Output o,std::uint32_t id) { return o.sink && usable(id); }
void emit(Output o,std::uint32_t id,int x,int y,int sw,int sh,int dw,int dh,
          float alpha,std::uint32_t blend,std::uint32_t flags,bool scaled) {
    const Command command={id,x,y,sw,sh,dw,dh,flags,blend,alpha,scaled};o.sink(command,o.context);
}
}
bool sprite(Output o,std::uint32_t id,int x,int y,float a,std::uint32_t b,std::uint32_t f,int w,int h) {
    if(!good(o,id))return false;
    const auto* s=usable(id);if(w==-1)w=s->width;if(h==-1)h=s->height;
    // Sized BlitEx changes the source extent and destination equally. It does
    // not scale the sprite's full rectangle; -1 alone means its original size.
    emit(o,id,x,y,w,h,w,h,a,b,f,false);return true;
}
bool stretch(Output o,std::uint32_t id,int x,int y,int w,int h,float a,std::uint32_t b) {
    if(!good(o,id))return false;
    const auto* s=usable(id);emit(o,id,x,y,s->width,s->height,w,h,a,b,0,true);return true;
}
bool horizontal(Output o,std::uint32_t id,int x,int y,int n,float a,std::uint32_t b,std::uint32_t f) {
    if(n<=0)return true;
    if(!good(o,id))return false;
    const auto* s=usable(id);int at=x;
    if(assets::ui_texture_name_id(id)==1) {
        while(at+s->width<x+n) { sprite(o,id,at,y,a,b,f);at+=s->width; }
        return sprite(o,id,at,y,a,b,f,x+n-at,s->height);
    }
    return sprite(o,id,x,y,a,b,f,n,s->height);
}
bool vertical(Output o,std::uint32_t id,int x,int y,int n,float a,std::uint32_t b,std::uint32_t f) {
    if(n<=0)return true;
    if(!good(o,id))return false;
    const auto* s=usable(id);int at=y;
    if(assets::ui_texture_name_id(id)==1) {
        while(at+s->height<y+n) { sprite(o,id,x,at,a,b,f);at+=s->height; }
        return sprite(o,id,x,at,a,b,f,s->width,y+n-at);
    }
    return sprite(o,id,x,y,a,b,f,s->width,n);
}
bool rect(Output o,std::uint32_t id,int x,int y,int w,int h,float a,std::uint32_t b) {
    if(!good(o,id))return false;
    const auto* s=usable(id);
    if(assets::ui_texture_name_id(id)!=1)return sprite(o,id,x,y,a,b,0,w,h);
    int at_x=x,at_y=y,tail_h=0;
    // Original order is complete columns, right column, bottom row, corner.
    // tail_h really starts at zero and is set only in the full-column loop.
    // Keep that narrow-width source behavior instead of repairing the tiler.
    while(at_x+s->width<x+w) {
        while(at_y+s->height<y+h) { sprite(o,id,at_x,at_y,a,b);at_y+=s->height; }
        tail_h=y+h-at_y;at_x+=s->width;at_y=y;
    }
    const int tail_w=x+w-at_x;
    while(at_y+s->height<y+h) { sprite(o,id,at_x,at_y,a,b,0,tail_w,s->height);at_y+=s->height; }
    at_x=x;
    while(at_x+s->width<x+w) { sprite(o,id,at_x,at_y,a,b,0,s->width,tail_h);at_x+=s->width; }
    return sprite(o,id,at_x,at_y,a,b,0,tail_w,tail_h);
}
bool frame(Output o,int x,int y,int w,int h,const FramePiece (&p)[8],float a,std::uint32_t b,bool left) {
    if(w<=0 || h<=0)return true;
    for(int i=0;i<8;++i)if(!good(o,p[i].id))return false;
    const auto *tl=usable(p[0].id),*tr=usable(p[2].id),*br=usable(p[4].id),*bl=usable(p[6].id);
    horizontal(o,p[1].id,x+(left?tl->width:0),y,w-(left?tl->width:0)-tr->width,a,b,p[1].flags);
    horizontal(o,p[5].id,x+(left?bl->width:0),y+h-bl->height,w-(left?bl->width:0)-br->width,a,b,p[5].flags);
    if(left)vertical(o,p[7].id,x,y+tl->height,h-tl->height-bl->height,a,b,p[7].flags);
    vertical(o,p[3].id,x+w-tr->width,y+tr->height,h-tr->height-br->height,a,b,p[3].flags);
    if(left)sprite(o,p[0].id,x,y,a,b,p[0].flags);
    sprite(o,p[2].id,x+w-tr->width,y,a,b,p[2].flags);
    if(left)sprite(o,p[6].id,x,y+h-bl->height,a,b,p[6].flags);
    return sprite(o,p[4].id,x+w-br->width,y+h-br->height,a,b,p[4].flags);
}
bool fill_frame(Output o,int x,int y,int w,int h,const FramePiece (&p)[8],std::uint32_t fill,float a,std::uint32_t b,bool left) {
    for(int i=0;i<8;++i)if(!good(o,p[i].id))return false;
    if(!good(o,fill))return false;
    const auto *tl=usable(p[0].id),*br=usable(p[4].id);
    rect(o,fill,x+tl->width,y+tl->height,w-tl->width-br->width,h-tl->height-br->height,a,b);
    return frame(o,x,y,w,h,p,a,b,left);
}
bool bar(Output o,int x,int y,int w,std::uint32_t cap,std::uint32_t middle,float a,std::uint32_t b,int align,TextAnchor* anchor) {
    if(!good(o,cap) || !good(o,middle))return false;
    const auto *l=usable(cap),*m=usable(middle);
    sprite(o,cap,x,y,a,b,0);
    if(assets::ui_texture_name_id(middle)==1)horizontal(o,middle,x+l->width,y,w-2*l->width,a,b,0);
    else sprite(o,middle,x+l->width,y,a,b,0,w-2*l->width,m->height);
    sprite(o,cap,x+w-l->width,y,a,b,1);
    if(anchor)*anchor={align==1?x+l->width:x+w/2,y+m->height/2-3};
    return true;
}
bool bar_three(Output o,int x,int y,int w,std::uint32_t left,std::uint32_t right,std::uint32_t middle,float a,std::uint32_t b,int align,TextAnchor* anchor) {
    if(!good(o,left) || !good(o,right) || !good(o,middle))return false;
    const auto *l=usable(left),*r=usable(right),*m=usable(middle);
    sprite(o,left,x,y,a,b,0);
    if(assets::ui_texture_name_id(middle)==1)horizontal(o,middle,x+l->width,y,w-l->width-r->width,a,b,0);
    else sprite(o,middle,x+l->width,y,a,b,0,w-l->width-r->width,m->height);
    sprite(o,right,x+w-r->width,y,a,b,0);
    if(anchor)*anchor={align==1?x+l->width:x+w/2,y+m->height/2-3};
    return true;
}
} }
