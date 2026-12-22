#pragma once
#include "starter_routes.hpp"
// The CLIENT uses 640 x 448 logical coordinates. Only drawing calls translate
// to the centered Xbox scanout. The model is composited after the frame.
namespace creation_ui {
using lobby_ui::piece;
using lobby_ui::top;
using lobby_ui::white;
using lobby_ui::black;
using roster_ui::measure;
using roster_ui::text;
using roster_ui::center;
constexpr unsigned selected=0xffffff00,blue=0xff0a3246;

unsigned animation_phase(){
    // Limit changes to cached panels while keeping the original asymmetric
    // 0.5 s fade out and 1/3 s fade in for the active directional arrows.
    if(l.which==review_page)return 0;
    if(l.which==name_page)return (g.tick/500)&1;
    return g.tick/100;
}
unsigned pulse(){
    const unsigned ms=(g.tick%833);
    return ms<500?255-190*ms/500:65+190*(ms-500)/333;
}
void base(Canvas &c){
    c.box(0,0,640,480,black);
    piece(c,32,0,0,640,448);
}
void heading(Canvas &c,const char *name,int x=320,int y=8){
    const int w=measure(c,name)+64,left=x-w/2;
    piece(c,33,left,y);piece(c,34,left+16,y,w-32);piece(c,33,left+w-16,y,0,0,1);
    center(c,x,y+1,name,white);
}
void paper_inset(Canvas &c,int x,int y,int w,int h){
    piece(c,35,x+20,y+18,w-40,h-37);
    piece(c,44,x,y);piece(c,45,x+20,y,w-40);piece(c,46,x+w-20,y);
    piece(c,47,x,y+18,20,h-37);piece(c,52,x+w-20,y+18,20,h-37);
    piece(c,48,x,y+h-19);piece(c,49,x+20,y+h-19,w-40);piece(c,50,x+w-20,y+h-19);
}
void rails(Canvas &c,int x,int y,int w,int h,int nx=2,int ny=3){
    piece(c,37,x+11,y,w-22);piece(c,40,x+11,y+h-18,w-22);
    for(int i=1;i<=nx;++i){
        int u=x+i*w/(nx+1)-9;
        piece(c,38,u,y);piece(c,41,u,y+h-18);
    }
    for(unsigned side=0;side<2;++side){
        int edge=side?x+w-11:x;
        piece(c,36,edge,y,0,0,side);piece(c,42,edge,y+11,11,h-29,side);
        piece(c,39,edge,y+h-18,0,0,side);
        for(int i=1;i<=ny;++i)piece(c,43,edge,y+i*h/(ny+1)-8,0,0,side);
    }
}
void stone(Canvas &c,int x,int y,int w,bool active){
    const unsigned n=active?56:53;
    piece(c,n,x,y);piece(c,n+1,x+11,y,w-22);piece(c,n+2,x+w-11,y);
}
void strip(Canvas &c,int x,int y,int w){
    piece(c,25,x,y);piece(c,26,x+13,y,w-26);piece(c,25,x+w-13,y,0,0,1);
}
void footer(Canvas &c,unsigned action){
    int a=115+measure(c,word(217));
    strip(c,50,408,a-5+measure(c,word(action)));
    c.pad_button(70,412+top,'B');text(c,95,408,word(217),black,640,false);
    c.pad_button(a,412+top,'A');text(c,a+25,408,word(action),black,640,false);
}
// Use the original 17-pixel line step. Where a word would overflow a row,
// move the whole word to the next one rather than cutting it at the edge.
void help_text(Canvas &c,int x,int y,int w,const char *description,int lines){
    for(int spacing=1;spacing>=0;--spacing){
        char chunks[8][96]{};
        int n=0;
        const char *p=description;
        while(*p&&n<lines){
            while(*p==' ')++p;
            int width=0,split=0,len=0;
            while(p[len]&&p[len]!='\n'&&len<95){
                width+=glyphs[(unsigned char)p[len]].advance+spacing;
                if(width>w)break;
                if(p[len]==' ')split=len;
                ++len;
            }
            if(p[len]&&p[len]!='\n'&&p[len]!=' '&&split)len=split;
            memcpy(chunks[n++],p,len);
            p+=len;if(*p=='\n')++p;
        }
        if(*p&&spacing)continue;
        for(int i=0;i<n;++i){
            if(spacing)text(c,x,y+i*17,chunks[i],black,x+w,false);
            else c.text(x,y+top+i*17,chunks[i],black,x+w);
        }
        return;
    }
}
void races_page(Canvas &c){
    roster_ui::frame(c,word(257));
    const unsigned first=g.race_index>9?g.race_index-9:0;
    for(unsigned j=0;j<10;++j){
        const unsigned row=j+first;
        const auto &r=rows[row<11?row:0];
        const auto *extra=row>=11&&row-11<s.race_count?&s.offered[row-11]:nullptr;
        int y=48+24*j;
        bool active=row==g.race_index;
        stone(c,15,y,190,active);stone(c,205,y,117,active);
        char name[64];
        const char *label=extra?extra->name:word(races[r.race].name);
        if(!extra&&!r.race){
            snprintf(name,sizeof name,"%s-%s",label,word(r.city==1?459:460));
            label=name;
        }
        text(c,26,y,label,active?selected:white,199);
        if(active){
            center(c,263,y,word(163+g.draft.sex),selected);
            const bool female=g.draft.sex!=0;
            piece(c,female?126:128,206,y+5,0,0,!female,female?pulse():255);
            piece(c,female?128:127,309,y+5,0,0,0,female?255:pulse());
        }
    }
    piece(c,81,322,48);piece(c,82,322,60,13,215);piece(c,83,322,275);
    piece(c,84,321,48+225*first/(1+s.race_count));
    paper_inset(c,15,293,325,100);
    const auto *extra=offered_race(g.draft.race);
    help_text(c,26,297,303,extra?extra->help:word(raceHelp[g.race_index<11?g.race_index:0]),5);
    footer(c,212);
}
int stat_value(unsigned i){
    const auto &d=g.draft;
    const auto *extra=offered_race(d.race);
    int bonus=d.profession<15?jobs[d.profession].bonus[i]:s.totem.bonus[i];
    return 60+(extra?extra->bonus[i]:races[d.race<10?d.race:0].bonus[i])+bonus+int(d.stats[i]);
}
void left_scroll(Canvas &c){
    paper_inset(c,12,48,262,348);
    rails(c,1,37,284,377);
}
void classes(Canvas &c){
    const bool adjusting=l.which==stat_page;
    base(c);heading(c,word(adjusting?603:258));left_scroll(c);
    piece(c,51,285,48,340,348);
    rails(c,274,37,362,377,3,2);
    unsigned job=g.draft.profession;
    const bool offered=available(15);
    for(unsigned i=0;i<(offered?16u:15u);++i){
        const bool active=order[i]==job;
        const int y=(offered?77:87)+19*i;
        if(active)piece(c,85,28,y-8,0,0,0,adjusting?255:pulse());
        text(c,60,y-11,job_name(order[i]),!available(i)?0xff595959:active?selected:black,267,false);
    }
    const unsigned t=g.tick%2000,weight=(t>1000?2000-t:t)*255/1000;
    const unsigned tint=white-((weight*245/255)<<16)-((weight*205/255)<<8)-weight*185/255;
    for(int i=-1;i<7;++i){
        const int y=89+24*i;
        const bool active=adjusting&&i==int(l.cursor);
        const bool primary=i<0||((job<15?jobs[job].focus:s.totem.focus)&(1u<<i));
        const unsigned color=active?selected:primary?tint:white;
        stone(c,295,y,235,active);stone(c,530,y,85,active);
        text(c,306,y,word(i<0?255:248+i),color,527,active||!primary);
        char value[16];
        snprintf(value,sizeof value,"%d",i<0?int(points()):stat_value(i));
        text(c,572-measure(c,value)/2,y,value,color,611,active||!primary);
        if(active){
            piece(c,126,531,y+5,0,0,0,pulse());
            piece(c,126,602,y+5,0,0,1,pulse());
        }
    }
    paper_inset(c,295,262,320,135);
    help_text(c,306,265,298,!adjusting&&job==15?s.totem.help:word(adjusting?202+l.cursor:380+job),7);
    footer(c,adjusting?216:212);
}
void split(Canvas &c,unsigned title){
    base(c);heading(c,word(title));left_scroll(c);
    for(unsigned i=0;i<4;i++)piece(c,59,285+31*(i&1),37+184*(i>>1),0,0,i);
    piece(c,60,285,405,62);
    rails(c,347,37,284,377);
    piece(c,91,358,48,262,348);
}
void customize(Canvas &c){
    split(c,259);
    const auto &d=g.draft;
    if(const auto *extra=offered_race(d.race)){
        LookRows view;
        text(c,52,70,extra->name,black,264,false);
        for(unsigned i=0;i<view.total;i++){
            const auto row=view.order[i];const auto &p=*view.current(row);
            int y=104+31*i;
            stone(c,30,y,234,l.cursor==i);
            text(c,40,y,p.name,l.cursor==i?selected:white,238);
            if(p.chip<=0xffffff)c.box(241,y+top+6,15,13,0xff000000|p.chip);
        }
        if(!view.total)text(c,43,110,"Default appearance",black,265,false);
        if(view.total&&l.cursor<view.total){
            auto row=view.order[l.cursor];const auto &step=*view.current(row);
            char label[48];snprintf(label,sizeof label,"%u / %u   %s",step.step+1,view.count[row],
                step.kind==1?"Body":"Server choice");
            text(c,42,356,label,black,267,false);
        }
        footer(c,216);return;
    }
    const unsigned values[]={d.face,d.style,d.length,d.color};
    constexpr int ox[]={9,23,1,5},oy[]={15,25,2,6};
    const LookRows view;
    for(unsigned j=0;j<4;++j){
        const int y=view.total?81+j*64:92+j*84;
        const bool active=j==l.cursor;
        piece(c,135,27,y);piece(c,135,147,y,0,0,1);
        const int art=y-(j==3?35:40);
        piece(c,131+j,122,art);
        if(active){
            piece(c,206+j,122+ox[j],art+oy[j],0,0,0,pulse());
            const int at=view.total?y-17:75+j*83;
            piece(c,85,73,at);piece(c,85,198,at,0,0,1);
        }
        const char *label=word(604+j);
        text(c,147-measure(c,label)/2,y+9,label,black,273,false);
        const int bar=view.total?y+29:122+85*j;
        piece(c,165,32,bar);piece(c,164,44,bar,196);piece(c,165,240,bar,0,0,1);
        piece(c,166,32+207*values[j]/(j==3?7:3),bar);
    }
    for(unsigned i=0;i<view.total&&i<2;i++){
        const auto &p=*view.current(view.order[i]);
        int y=319+37*i;
        stone(c,30,y,234,l.cursor==4+i);
        text(c,40,y,p.name,l.cursor==4+i?selected:white,238);
        if(p.chip<=0xffffff)c.box(241,y+top+6,15,13,0xff000000|p.chip);
    }
    footer(c,216);
}
void review(Canvas &c){
    split(c,261);
    const auto &d=g.draft;
    const auto *extra=offered_race(d.race);
    const char *identity[]={d.name,extra?extra->name:word(races[d.race<10?d.race:0].name),job_name(d.profession)};
    for(int j=0;j<3;++j)text(c,60,96+19*j,identity[j],black,266,false);
    for(unsigned j=0;j<7;++j){
        const int y=172+19*j;
        char v[16];snprintf(v,sizeof v,"%d",stat_value(j));
        text(c,60,y,word(248+j),black,197,false);
        text(c,200,y,v,black,260,false);
    }
    footer(c,218);
}
void details(Canvas &c){
    if(l.which!=review_page)return;
    auto &d=g.draft;
    const unsigned race=base_race(d.race);
    unsigned home=0;
    for(const auto &r:rows)if(r.race==race&&(race||r.city==d.city)){home=r.home;break;}
    if(!race&&(d.profession==1||d.profession==7))home=602;
    char label[64];snprintf(label,sizeof label,"%s:",word(406));
    center(c,490,340,label,white);
    // The disc groups the two Elf origins. The standard host has
    // distinct Elf spawns, and new Monks start at the western monastery.
    const char *place=home?word(home):"Server assigned";
    if(race==1||d.profession==4){
        for(const auto &r:origins::routes)
            if(r.race==race&&r.job==d.profession&&r.side==d.city){place=r.city;break;}
    }
    center(c,490,357,place,white);
}
// VIWndCharCreateName delegates to the single-line VIWndEdit at (90,75).
// Keep all 66 cells in place. Dim keys rejected by the name form.
void name_editor(Canvas &c){
    base(c);
    piece(c,51,90,75,452,220);rails(c,90,75,452,220);
    heading(c,word(260),316,51);
    piece(c,96,106,91,420,25);lobby_ui::outline(c,106,91,420,25);
    text(c,113,92,g.draft.name,white,521);
    if(animation_phase()==0){
        char left[24]{};memcpy(left,g.draft.name,caret<=max_name?caret:0);
        c.box(113+measure(c,left),top+96,2,16,selected);
    }
    constexpr int symbols[]={0,110,156,112,0,111,111,226,226,113,113,169,170,171,172,114,171};
    for(unsigned i=0;i<66;++i){
        char key=keymap[i];
        if(!key)continue;
        const bool letter=key>='A'&&key<='Z';
        const bool allowed=letter||key==1||key==3||key==5||key==9||key==10;
        int x=106+27*(i%11),y=120+27*(i/11);
        piece(c,107,x,y,0,0,0,allowed?230:110);
        if(l.cursor==i)piece(c,108,x,y);
        if(key>=32){
            if(letter&&!upper)key+=32;
            const char ch[]={key,0};
            center(c,x+13,y+1,ch,l.cursor==i?selected:allowed?white:dim);
        }else if(key!=2){
            auto id=symbols[(unsigned)key];
            piece(c,id,x+(26-parts[id].w)/2,y+(26-parts[id].h)/2,0,0,
                  key==10?1:key==8?2:0,allowed?255:96);
        }
        if(l.cursor==i){
            for(int k=0;k<2;k++){
                c.box(x,y+top+25*k,26,1,selected);
                c.box(x+25*k,y+top,1,26,selected);
            }
        }
    }
    c.pad_button(415,129+top,'X');text(c,439,124,"Erase",white,530);
    c.draw_pad(415,156+top,PAD_ICON_START);text(c,439,151,"Done",white,530);
    text(c,415,201,"4 to 12",white,530);
    text(c,415,220,"letters",white,530);
    const int w=155+measure(c,word(548))+measure(c,word(212))+measure(c,word(217));
    int x=316-w/2;
    strip(c,x,295,w);
    x+=20;
    const char button[]={'Y','A','B'};
    const int label[]={548,212,217};
    for(int i=0;i<3;++i){
        c.pad_button(x,299+top,button[i]);
        text(c,x+25,295,word(label[i]),black,620,false);
        x+=45+measure(c,word(label[i]));
    }
}
} // namespace creation_ui
void draw_create(Canvas &c){
    using namespace creation_ui;
    switch(l.which){
    case race_page:races_page(c);break;
    case class_page:case stat_page:classes(c);break;
    case name_page:name_editor(c);break;
    case look_page:customize(c);break;
    case review_page:review(c);break;
    default:base(c);break;
    }
}
