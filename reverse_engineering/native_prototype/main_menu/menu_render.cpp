#include "menu_render.hpp"
#include "assets/menu_assets.hpp"

namespace eqoa_menu {
namespace {
using namespace eqoa_menu_assets;
const uint32_t gold=0xffc3a364, ink=0xfff4ead3, muted=0xffc3c5bc;
struct Canvas {uint32_t* p; int w,h;};
uint32_t mix(uint32_t a,uint32_t b,unsigned k) {
    unsigned r=(((a>>16)&255)*(255-k)+((b>>16)&255)*k)/255;
    unsigned g=(((a>>8)&255)*(255-k)+((b>>8)&255)*k)/255;
    unsigned bl=((a&255)*(255-k)+(b&255)*k)/255;
    return 0xff000000|(r<<16)|(g<<8)|bl;
}
void pixel(Canvas& c,int x,int y,uint32_t v,unsigned alpha=255) {
    if(x>=0&&y>=0&&x<c.w&&y<c.h) {
        uint32_t& d=c.p[y*c.w+x]; d=alpha==255?v:mix(d,v,alpha);
    }
}
void rect(Canvas& c,int x,int y,int w,int h,uint32_t v,unsigned a=255) {
    for(int yy=y;yy<y+h;++yy) for(int xx=x;xx<x+w;++xx) pixel(c,xx,yy,v,a);
}
void border(Canvas& c,int x,int y,int w,int h,uint32_t v) {
    rect(c,x,y,w,1,v); rect(c,x,y+h-1,w,1,v);
    rect(c,x,y,1,h,v); rect(c,x+w-1,y,1,h,v);
}
int textwidth(const char* t) {int w=0;while(*t)w+=glyphs[(unsigned char)*t++].advance;return w;}
void text(Canvas& c,int x,int y,const char* t,uint32_t color=ink,bool shadow=true) {
    if(shadow) text(c,x+1,y+2,t,0xff080b0c,false);
    while(*t) {
        const Glyph& g=glyphs[(unsigned char)*t++];
        for(unsigned yy=0;yy<g.h;++yy) for(unsigned xx=0;xx<g.w;++xx) {
            unsigned a=font_pixels[(g.y+yy)*font_stride+g.x+xx];
            if(a)pixel(c,x+xx,y+yy,color,a);
        }
        x+=g.advance;
    }
}
void center(Canvas& c,int y,const char* t,uint32_t color=ink) {text(c,(640-textwidth(t))/2,y,t,color);}
void panel(Canvas& c,int x,int y,int w,int h) {
    rect(c,x+3,y+4,w,h,0xff000000,100);
    rect(c,x,y,w,h,0xff0d171b,228);
    border(c,x,y,w,h,0xff80673e); border(c,x+3,y+3,w-6,h-6,0xff2b393b);
    for(int i=0;i<4;++i) {
        int cx=(i&1)?x+w-1:x,cy=(i&2)?y+h-1:y;
        rect(c,(i&1)?cx-11:cx,cy,12,2,gold);
        rect(c,cx,(i&2)?cy-11:cy,2,12,gold);
    }
}
// New, code-authored images of original Xbox face buttons. Source PS2 prompt
// textures never enter this renderer. Black/White are the original small buttons.
void button(Canvas& c,int cx,int cy,char label,uint32_t color,int radius=13) {
    for(int y=-radius-2;y<=radius+2;++y) for(int x=-radius-2;x<=radius+2;++x) {
        int d=x*x+y*y; uint32_t v;
        if(d>(radius+2)*(radius+2)) continue;
        if(d>radius*radius) v=0xff151819;
        else {
            unsigned shade=(unsigned)((y+radius)*100/(2*radius));
            v=mix(color,0xff000000,shade);
            if(y<-radius/3) v=mix(v,0xffffffff,(unsigned)(-y)*55/radius);
        }
        pixel(c,cx+x,cy+y,v);
    }
    if(label) {char t[2]={label,0};text(c,cx-textwidth(t)/2,cy-12,t,0xff101415,false);}
}
void dpad(Canvas& c,int x,int y) {
    rect(c,x+8,y,10,27,0xffb1b6b5);rect(c,x,y+8,27,10,0xffb1b6b5);
    rect(c,x+10,y+2,6,23,0xff444b4d);rect(c,x+2,y+10,23,6,0xff444b4d);
}
void start_button(Canvas& c,int x,int y) {
    rect(c,x,y,29,17,0xff252d30);border(c,x,y,29,17,0xffa9adab);
    for(int i=0;i<7;++i)rect(c,x+11+i,y+3+i/2,1,11-i,0xffdadccf);
}
void footer(Canvas& c,const MenuState& s) {
    if(!s.controller_connected) {
        panel(c,101,420,438,40);center(c,427,"Connect an Xbox controller",0xfff0c97c);return;
    }
    if(s.screen==Screen::Title) {
        center(c,430,"ORIGINAL XBOX  /  OFFLINE PROTOTYPE",muted);return;
    }
    rect(c,40,424,560,1,0xff6c5f41,200);
    button(c,65,447,'A',0xff59c340);text(c,86,435,"Select");
    button(c,211,447,'B',0xffe84c3f);text(c,232,435,"Back");
    dpad(c,353,433);text(c,389,435,s.screen==Screen::Options?"Navigate / Adjust":"Navigate");
}
void row(Canvas& c,int y,const char* t,bool selected) {
    if(selected) {
        rect(c,207,y-3,226,43,0xffb79a52,48);border(c,207,y-3,226,43,0xffa18b56);
        for(int d=0;d<7;++d)rect(c,218+d,y+9+d,1,15-2*d,gold);
    }
    center(c,y+3,t,selected?0xfffff0c6:muted);
}
void brightness_label(Canvas& c,const MenuState& s,int y) {
    char n[5];int value=s.brightness,k=0;
    if(value>=100)n[k++]='1';
    n[k++]=(char)('0'+(value/10)%10);n[k++]=(char)('0'+value%10);n[k++]='%';n[k]=0;
    text(c,442,y,n,gold);
}
}

void render(const MenuState& s,uint32_t* argb,unsigned width,unsigned height) {
    if(!argb)return;
    Canvas c={argb,(int)width,(int)height};
    if(width!=640||height!=480) {rect(c,0,0,c.w,c.h,0xff0d171b);return;}
    bool title=s.screen==Screen::Title;
    const uint8_t* l=title?title_left:menu_left;
    const uint8_t* r=title?title_right:menu_right;
    const uint32_t* lp=title?title_left_palette:menu_left_palette;
    const uint32_t* rp=title?title_right_palette:menu_right_palette;
    for(int y=0;y<480;++y) {
        if(y<16||y>=464) {rect(c,0,y,640,1,0xff24271e);continue;}
        int sy=y-16;
        for(int x=0;x<640;++x) {
            uint32_t v=x<320?lp[l[sy*512+x]]:rp[r[sy*512+x-320]];
            unsigned rr=((v>>16)&255)*s.brightness/100;
            unsigned gg=((v>>8)&255)*s.brightness/100;
            unsigned bb=(v&255)*s.brightness/100;
            if(rr>255)rr=255;
            if(gg>255)gg=255;
            if(bb>255)bb=255;
            c.p[y*640+x]=0xff000000|(rr<<16)|(gg<<8)|bb;
        }
    }
    switch(s.screen) {
    case Screen::Title:
        panel(c,197,313,246,49);start_button(c,224,329);text(c,270,324,"Press START");
        break;
    case Screen::Main:
        panel(c,193,157,254,192);
        row(c,179,"Play",s.selected==0);row(c,235,"Network",s.selected==1);row(c,291,"Options",s.selected==2);
        break;
    case Screen::Play:
        panel(c,66,143,508,236);center(c,160,"PLAY",gold);
        center(c,199,"Offline prototype");
        center(c,236,"The menu is running locally on Xbox.",muted);
        center(c,266,"Game-world connection is not yet available.",muted);
        center(c,325,"Press A or B to return",gold);
        break;
    case Screen::Network:
        panel(c,66,132,508,262);center(c,150,"NETWORK",gold);
        center(c,190,"Offline mode");
        center(c,228,"This build does not connect to a server.",muted);
        center(c,258,"A network connection is not required.",muted);
        center(c,307,"FRONTIERS MENU PROTOTYPE",gold);
        center(c,337,"MENU1-20260911-A",muted);
        break;
    case Screen::Options: {
        panel(c,94,131,452,261);center(c,148,"OPTIONS",gold);
        const char* names[]={"Menu brightness","Controller guide","Reset settings"};
        for(int i=0;i<3;++i) {
            int y=197+i*51;
            if(s.option==i) {rect(c,114,y-3,412,42,0xffb79a52,48);border(c,114,y-3,412,42,0xffa18b56);}
            text(c,132,y+3,names[i],s.option==i?ink:muted);
            if(i==0)brightness_label(c,s,y+3);
        }
        center(c,358,"Settings last until the application closes.",muted);
        break;
    }
    case Screen::Controls:
        panel(c,71,125,498,277);center(c,140,"ORIGINAL XBOX CONTROLS",gold);
        button(c,110,197,'A',0xff59c340);text(c,135,185,"Select / Continue");
        button(c,110,233,'B',0xffe84c3f);text(c,135,221,"Back");
        dpad(c,96,257);text(c,135,256,"Move / Adjust settings");
        start_button(c,95,300);text(c,135,294,"START  Continue");
        button(c,408,197,'X',0xff509fea);text(c,433,185,"X");
        button(c,408,233,'Y',0xffefcd36);text(c,433,221,"Y");
        button(c,408,270,0,0xfff2f1e8,9);text(c,433,258,"White");
        button(c,408,307,0,0xff3b4146,9);text(c,433,295,"Black");
        center(c,362,"X, Y, White and Black are unused in this menu.",muted);
        break;
    }
    footer(c,s);
}
}
