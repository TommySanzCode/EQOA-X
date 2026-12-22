// Native reconstruction from the user's CLIENT and VIWndStartMenu,
// VIWndMainMenu. All coordinates here are relative to the 448-line field.
namespace menu_display {
constexpr unsigned white=0xffffffff,black=0xff000000,lit=0xff0a3246,yellow=0xffffff00;
constexpr unsigned class_icon[]={23,19,18,21,16,11,20,13,22,12,15,17,14,24,251};
static_assert(sizeof(start_data::titles)/sizeof(unsigned)==sizeof(menus)/sizeof(*menus));
static_assert(parts[84].h==15 && parts[150].h==26 && parts[85].h==17);
using field_display::text;
using field_display::length;
constexpr int top=field_display::top;

void reticle(Canvas &c,float alpha){
    const unsigned fade=field_display::opacity(alpha);
    for(int y=0;y<32;y++)for(int x=0;x<32;x++){
        const unsigned pixel=start_data::reticle[32*y+x];
        c.blend(304+x,208+y+top,pixel,((pixel>>24)*fade+127)/255);
    }
}

struct Paint {
    Canvas &c;
    void piece(unsigned id,int x,int y,int w=0,int h=0,int flip=0){
        c.part(id,x,y+top,w,h,flip);
    }
    void label(int x,int y,const char *s,unsigned color,bool shadow=true,int left=0,int right=640){
        const int start=x-(length(s)>>1);
        if(shadow)text(c,start+2,y-8,s,black,1,left,right);
        text(c,start,y-10,s,color,1,left,right);
    }
    void rail(int x,int w){
        piece(37,x,37,w);piece(38,x+w/2-parts[38].w/2,37);
        piece(40,x,313,w);piece(41,x+w/2-parts[41].w/2,313);
    }
    void frame(){
        // Top strip, left inset frame, statistics texture. Only the central
        // portion of the world is framed. Its interior stays transparent.
        piece(32,-1,-1,642,48);
        piece(35,19,66,136,228);
        piece(45,19,48,136);piece(49,19,294,136);
        piece(47,-1,66,20,228);piece(52,155,66,20,228);
        piece(44,-1,48);piece(46,155,48);piece(48,-1,294);piece(50,155,294);
        piece(51,451,48,199,265);
        rail(-1,177);rail(451,200);
        piece(37,176,37,264);piece(40,176,313,264);
        piece(42,440,48,11,265,1);
        piece(36,440,37,0,0,1);piece(39,440,313,0,0,1);
        for(int i=1;i<=2;++i){
            piece(38,176+i*(275/3-parts[38].w/2),37);
            piece(41,176+i*(275/3-parts[41].w/2),313);
        }
        for(int i=1;i<=3;++i)piece(43,440,37+i*(294/4-parts[43].h/2),0,0,1);
    }
    // VIUIWindow style 1. The border is made from the two-pixel UI pieces.
    void outline(int x,int y,int w,int h){
        piece(101,x,y);piece(103,x+w-2,y);
        piece(105,x,y+h-2);piece(106,x+w-2,y+h-2);
        piece(102,x+2,y,w-4);piece(102,x+2,y+h-2,w-4);
        piece(104,x,y+2,2,h-4);piece(104,x+w-2,y+2,2,h-4);
    }
    void heading(const char *s){
        int w=length(s)+64;if(w>620)w=620;
        const int x=(640-w)/2;
        piece(33,x,8);piece(34,x+16,8,w-32);piece(33,x+w-16,8,0,0,1);
        const int cy=8+parts[34].h/2-3;
        // Long character and class names pan inside the original plaque.
        // Reset on a title change, even if the new name is the same width.
        static field_display::Scroll heading_scroll{};
        unsigned key=0;
        for(const char *p=s;*p;++p)key=key*131+(unsigned char)*p;
        int at=x+14+heading_scroll.update(key,length(s),w-28,true);
        text(c,at+2,cy-8,s,black,1,x+14,x+w-14);
        text(c,at,cy-10,s,white,1,x+14,x+w-14);
    }
    void row(int i,const char *name,bool selected,float alpha){
        const int y=56+27*i;
        piece(141,18,y);piece(150,42,y,92);piece(142,134,y);
        label(88,y+10,name,selected?lit:black,false,18,158);
        if(selected){
            const auto &a=parts[85];
            c.blit(a.id,18,y+2+top,a.x,a.y,a.w,a.h,0,0,0,field_display::opacity(alpha));
        }
    }
    void scroll(unsigned first,unsigned count){
        piece(81,175,46);piece(82,175,58,13,245);piece(83,175,303);
        piece(84,174,start_menu::slider(first,count));
    }
    void button(int y,char key,int caption){
        c.pad_button(20,y+top,key);
        text(c,42,y-5,word(caption),black,1);
    }
    void stats(){
        int cls=s.player.who.profession;
        if(cls>=0&&cls<15){
            const unsigned id=class_icon[cls];
            piece(130,485,48);
            piece(id,542-parts[id].w/2,48+(cls==14));
        }
        int y=96;
        auto line=[&](const char *str,unsigned color){
            label(545,y,str,color,true,452,640);y+=17;
        };
        auto title=[&](int id){line(word(id),yellow);};
        char value[40];
        title(919);snprintf(value,sizeof value,"%d/%d",s.hp,s.max_hp);line(value,white);
        title(466);snprintf(value,sizeof value,"%d/%d",s.power,s.max_power);line(value,white);
        title(242);snprintf(value,sizeof value,"%d",s.stats[14]);line(value,white);
        title(18);
        for(auto &part:g.menu_location_rows)if(*part)line(part,white);
        title(479);snprintf(value,sizeof value,"%u",s.coin);line(value,white);
        title(15);
        char effects[8*64]={};
        for(unsigned i=0;i<s.effect_count&&i<8;++i){
            size_t at=strlen(effects);
            snprintf(effects+at,sizeof effects-at,"%s%.59s",i?"    ":"",s.effects[i].name);
        }
        static field_display::Scroll status{};
        unsigned key=0;for(const char *p=effects;*p;p++)key=key*131+(unsigned char)*p;
        const int x=465+status.update(key,length(effects),160,true);
        text(c,x+2,y-6,effects,black,1,465,625);
        text(c,x,y-8,effects,white,1,465,625);
    }
};

void lower(Canvas &c){
    Paint p{c};
    p.piece(32,0,331,640,117);
    // VIWndChat::OnDrawSelf, fixed mode. The right and bottom edges
    // continue outside the field, so clip at the edge of the 448-line area.
    c.box(203,333+top,437,115,0xff010b0a);
    p.piece(101,201,331);p.piece(102,203,331,437);
    p.piece(104,201,333,2,115);
}
void draw(Canvas &c){
    Paint p{c};
    const auto &menu=start_entries::current();
    p.frame();
    for(unsigned i=l.first;i<menu.count&&i<l.first+start_menu::visible;i++)
        p.row(i-l.first,word(menu.items[i].word),i==l.cursor,g.menu_cursor.alpha);
    p.scroll(l.first,menu.count);
    if(start_entries::in_auction())p.heading(word(1672));
    else if(l.which)p.heading(word(start_data::titles[l.which]));
    else{
        const auto &a=s.player.who;
        char bar[128];
        snprintf(bar,sizeof bar,"%.23s: %s %u %s",a.name,word(503),unsigned(a.level),
                 creation_ui::player_class(a,notes::roster_id));
        p.heading(bar);
    }
    p.stats();
    p.button(260,'A',212);p.button(279,'B',161);
    g.menu_cursor.animate(g.tick);
}
}
