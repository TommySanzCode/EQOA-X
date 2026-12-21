// VIUI atlas and the original ARIALUI glyphs. The frame buffer is write
// combined, so perform alpha blending only on partially covered texels.
#pragma once
#include "ui_data.hpp"
#include "menu_assets.hpp"
#include "media.h"
#include "pad_icons.h"
#include "hud_tiles.h"
#include <stdio.h>
#include <string.h>
#include <math.h>
namespace ui {
using namespace disc_ui;
using namespace eqoa_menu_assets;
constexpr unsigned gold=0xffffd089,sand=0xffcebd9c,ivory=0xfffff8db,sea=0xff9bddf8,
                   ink=0xff0d101b,green=0xff8ae153,red=0xffec8179,dim=0xff87919a;
struct Picture {unsigned key,w,h;const unsigned *data;bool cropped;};
inline const Picture *sheet(unsigned id,bool panel=false){
    // Keep the frequently referenced sheet and a small working set of tiles.
    static unsigned main[512*512],tiles[128*128*6];
    // Six item panels plus frame tiles and slot icons can occupy more
    // than 16 entries even when their pixels still fit the original pool.
    static Picture primary{},other[48];
    static unsigned at,n;
    if(id==primary.key&&primary.data)return &primary;
    for(unsigned i=0;i<n;i++)if(other[i].key==id&&(panel||!other[i].cropped))return &other[i];
    unsigned l=0,r=sizeof sheets/sizeof *sheets;
    while(l<r){
        unsigned i=(l+r)/2;
        if(sheets[i].id<id)l=i+1;else r=i;
    }
    if(l>=sizeof sheets/sizeof *sheets||sheets[l].id!=id)return nullptr;
    const auto &f=sheets[l];
    // Two loot columns can reference twelve 128x64 images at once.
    // Only VIWndList requests this crop. A later square icon request
    // for the same ID still loads the full sheet, including the bottom.
    const bool crop=panel&&f.w==128&&f.h==64;
    const unsigned height=crop?44:f.h;
    const auto pixels=f.w*height;
    if(pixels>512*512)return nullptr;
    if(id==parts[1].id||pixels>sizeof tiles/sizeof *tiles){
        primary={};
        if(!media_fetch("data\\ui.pix",f.offset,main,pixels*4))return nullptr;
        primary={id,f.w,f.h,main,false};return &primary;
    }
    if(at+pixels>sizeof tiles/sizeof *tiles||n==sizeof other/sizeof *other){memset(other,0,sizeof other);n=at=0;}
    if(!media_fetch("data\\ui.pix",f.offset,tiles+at,pixels*4))return nullptr;
    other[n]={id,f.w,height,tiles+at,crop};at+=pixels;
    return &other[n++];
}
struct Canvas {
    unsigned *pixels,pitch;
    unsigned *tiles=nullptr;
    void prepare(int x,int y,int w,int h){
        if(tiles&&w>0&&h>0)hud_rect(pixels,tiles,x,y,w,h);
    }
    void dot(int x,int y,unsigned color){
        if((unsigned)x<640&&(unsigned)y<480){
            if(tiles)hud_touch(pixels,tiles,x,y);
            pixels[y*pitch+x]=color;
        }
    }
    void blend(int x,int y,unsigned pixel,unsigned alpha){
        if(!alpha||(unsigned)x>=640||(unsigned)y>=480)return;
        if(tiles)hud_touch(pixels,tiles,x,y);
        unsigned &dest=pixels[y*pitch+x];
        if(alpha>=250){dest=pixel|0xff000000;return;}
        const unsigned orig=dest,a=alpha,b=256-a;
        unsigned coverage=a+(((orig>>24)*b)>>8);
        dest=(coverage<<24)|((((orig&0xff00ff)*b+(pixel&0xff00ff)*a)>>8)&0xff00ff)|
                ((((orig&0xff00)*b+(pixel&0xff00)*a)>>8)&0xff00);
    }
    void box(int x,int y,int w,int h,unsigned color){
        if(x<0){w+=x;x=0;}if(x+w>640)w=640-x;
        if(y<0){h+=y;y=0;}if(y+h>480)h=480-y;
        if(w<=0||h<=0)return;
        prepare(x,y,w,h);
        for(int j=0;j<h;j++){
            auto *row=pixels+(y+j)*pitch+x;
            unsigned count=w;
            __asm__ __volatile__("rep stosl" : "+D"(row),"+c"(count) : "a"(color) : "memory");
        }
    }
    int width(const char *s){
        int n=0;while(*s)n+=glyphs[(unsigned char)*s++].advance;
        return n;
    }
    void text(int x,int y,const char *s,unsigned color=ivory,int end=615){
        for(;*s;++s){
            auto &g=glyphs[(unsigned char)*s];if(x+g.w>end)break;
            for(int j=0;j<g.h;j++)for(int i=0;i<g.w;i++){
                unsigned a=font_pixels[(g.y+j)*font_stride+g.x+i];
                if(a)blend(x+i,y+j,color,a);
            }
            x+=g.advance;
        }
    }
    void center(int y,const char *s,unsigned color=ivory,int x=320){
        text(x-width(s)/2,y,s,color);
    }
    void draw_pad(int x,int y,unsigned id){
        const unsigned *src=pad_icon(id);
        if(!src)return;
        for(int j=0;j<PAD_ICON_SIZE;++j)for(int i=0;i<PAD_ICON_SIZE;++i){
            const unsigned pixel=*src++;
            blend(x+i,y+j,pixel,pixel>>24);
        }
    }
    void pad_button(int x,int y,char key){
        draw_pad(x,y,key=='A'?PAD_ICON_A:key=='B'?PAD_ICON_B:
                     key=='X'?PAD_ICON_X:key=='Y'?PAD_ICON_Y:PAD_ICON_COUNT);
    }
    void pad_hint(int x,int y,char button,const char *label){
        const int left=x-(width(label)+23)/2;
        pad_button(left,y+1,button);
        text(left+24,y+2,label,ink);
        text(left+22,y,label,ivory);
    }
    // Only call for authored controller legends, never player names,
    // dialogue, typed input or untrusted messages from the server.
    // [Back] is the physical button. In "B  Back", Back is the action.
    static unsigned legend_key(const char *p,int n){
        struct Key {char name[7];unsigned char id;};
        static constexpr Key keys[]={
            {"A",PAD_ICON_A},{"B",PAD_ICON_B},{"X",PAD_ICON_X},{"Y",PAD_ICON_Y},
            {"Start",PAD_ICON_START},{"[Back]",PAD_ICON_BACK},
            {"Black",PAD_ICON_BLACK},{"White",PAD_ICON_WHITE},
            {"LT",PAD_ICON_LT},{"RT",PAD_ICON_RT},{"D-pad",PAD_ICON_DPAD},
            {"Up",PAD_ICON_DPAD_UP},{"Down",PAD_ICON_DPAD_DOWN},
            {"Left",PAD_ICON_DPAD_LEFT},{"Right",PAD_ICON_DPAD_RIGHT},
            {"LS",PAD_ICON_LEFT_STICK},{"RS",PAD_ICON_RIGHT_STICK},
            {"L3",PAD_ICON_LEFT_STICK_CLICK},{"R3",PAD_ICON_RIGHT_STICK_CLICK},
        };
        if(n>0&&n<=6)for(auto &k:keys)
            if(*p==*k.name&&!k.name[n]&&!memcmp(p,k.name,n))return k.id;
        return PAD_ICON_COUNT;
    }
    int legend(const char *s,int x,int y,unsigned color,bool draw){
        int pos=x;
        for(auto p=s;*p;p++){
            if(*p!=' '&&(p==s||p[-1]==' ')){
                int n=1;
                while(p[n]&&p[n]!=' ')++n;
                const unsigned key=legend_key(p,n);
                if(key!=PAD_ICON_COUNT){
                    if(draw)draw_pad(pos,y+1,key);
                    pos+=PAD_ICON_SIZE+1;
                    p+=n-1;
                    continue;
                }
            }
            char ch[]={*p,0};
            if(draw)text(pos,y,ch,color,640);
            pos+=glyphs[(unsigned char)*p].advance;
        }
        return pos-x;
    }
    void prompt(int y,const char *s,unsigned color=ivory,int x=320){
        const int w=legend(s,0,0,color,false);
        legend(s,x-w/2,y,color,true);
    }
    unsigned wrap(int x,int y,int w,const char *s,int lines,unsigned color=ivory,int skip=0){
        unsigned left=0;
        while(*s){
            char line[160]{};int n=0,last=-1,len=0;
            while(s[n]&&s[n]!='\n'&&n<159){
                len+=glyphs[(unsigned char)s[n]].advance;
                if(len>w&&n>0)break;
                if(s[n]==' ')last=n;
                n++;
            }
            if(s[n]&&s[n]!='\n'&&last>0)n=last;
            memcpy(line,s,n);s+=n;
            if(*s=='\n')s++;
            else while(*s==' ')s++;
            if(skip>0)skip--;
            else if(lines>0){text(x,y,line,color,x+w);y+=20;--lines;}
            else left++;
        }
        return left;
    }
    void blit(unsigned id,int x,int y,int sx,int sy,int w,int h,int dw=0,int dh=0,unsigned flags=0,unsigned alpha=255,bool tile=false){
        const Picture *p=sheet(id,sy==0&&h==44&&w==114);
        if(!p||w<=0||h<=0||sx<0||sy<0||sx+w>(int)p->w||sy+h>(int)p->h)return;
        if(!dw)dw=w;if(!dh)dh=h;
        for(int j=0;j<dh;++j){
            int v=tile?j%h:j*h/dh;
            if(flags&2)v=h-1-v;
            const unsigned *row=p->data+(sy+v)*p->w+sx;
            int column=0;
            for(int i=0;i<dw;++i){
                int u=tile?column:i*w/dw;
                if(++column==w)column=0;
                unsigned c=row[(flags&1)?w-1-u:u];
                blend(x+i,y+j,c,((c>>24)*alpha+127)/255);
            }
        }
    }
    void part(unsigned id,int x,int y,int w=0,int h=0,int flags=-1){
        if(id>=252)return;
        auto &p=parts[id];
        blit(p.id,x,y,p.x,p.y,p.w,p.h,w,h,flags<0?p.flags:flags,p.alpha,true);
    }
    void icon(unsigned id,int x,int y,int size=32){
        if(!id)return;
        if(id<252){part(id,x,y);return;}
        if(auto p=sheet(id))blit(id,x,y,0,0,p->w,p->h,size,size);
    }
    void window(int x,int y,int w,int h){
        // Part 32 is tiled over solid ink on every panel. Blend the first
        // tile once in cached RAM and stream complete rows to the framebuffer.
        constexpr int tw=parts[32].w,th=parts[32].h;
        static_assert(tw>0&&tw<=640&&th>0&&th<=64);
        static unsigned pattern[th][640];
        static bool built=false;
        if(!built&&sheet(parts[32].id)){
            Canvas tile{pattern[0],640};
            tile.box(0,0,tw,th,ink);
            tile.part(32,0,0);
            for(auto &row:pattern)for(int at=tw;at<640;at+=tw)
                memcpy(row+at,row,sizeof(unsigned)*(at+tw>640?640-at:tw));
            built=true;
        }
        if(built&&x>=0&&y>=0&&w>=14&&h>=14&&x+w<=640&&y+h<=480){
            box(x+5,y+6,w-11,1,ink);
            box(x+5,y+h-7,w-11,1,ink);
            prepare(x+5,y+7,w-11,h-14);
            for(int j=0;j<h-14;j++){
                auto *to=pixels+(y+j+7)*pitch+x+7;
                to[-2]=to[-1]=to[w-14]=ink;
                memcpy(to,pattern[j%th],sizeof(unsigned)*(w-14));
            }
        }else{
            box(x+5,y+6,w-11,h-12,ink);
            part(32,x+7,y+7,w-14,h-14);
        }
        part(36,x,y);part(37,x+11,y,w-26);part(38,x+w-15,y);
        part(42,x,y+11,11,h-29);part(42,x+w-11,y+11,11,h-29,1);
        part(39,x,y+h-18);part(40,x+11,y+h-18,w-26);part(41,x+w-15,y+h-18);
    }
    void title(int x,int y,int w,const char *name){
        part(33,x,y);part(34,x+16,y,w-32);part(33,x+w-16,y,0,0,1);
        center(y+4,name,gold,x+w/2);
    }
    void row(int x,int y,int w,bool active){
        if(active){part(53,x,y);part(54,x+11,y,w-22);part(55,x+w-11,y);}
        else{part(56,x,y);part(57,x+11,y,w-22);part(58,x+w-11,y);}
    }
    void loading(){
        const unsigned id=parts[1].id;
        blit(id,82,96,37,0,475,107);
        blit(id,177,213,31,113,288,33);
        part(243,143,263);
        part(33,190,341);part(34,206,341,228);part(33,434,341,0,0,1);part(203,228,348);
    }
};
}
