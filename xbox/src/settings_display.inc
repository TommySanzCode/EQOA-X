// VIWndOptions presentation. All anchors are in the 448-line field. Use
// VIUIWindow's 17-line pitch and the disc's inner and outer frame pieces.
namespace option_ui {
using menu_display::Paint;
using menu_display::black;
using menu_display::white;
using menu_display::lit;
using field_display::top;
using field_display::text;
using field_display::length;
struct Panel {
    Paint p;
    int x,y;
    unsigned fade;
    Panel(Canvas &c,int w,int lines,unsigned title=0,int center=246):p{c}{
        const int h=48+17*lines;
        x=320-w/2;y=center-h/2;
        static start_menu::Cursor pulse{};
        static unsigned last=~0u;
        const unsigned current=l.which*16+l.cursor;
        if(last!=current){pulse.focus(g.tick);last=current;}
        else pulse.animate(g.tick);
        fade=field_display::opacity(pulse.alpha);
        p.piece(35,x+30,y+28,w-59,h-56);
        p.piece(45,x+30,y+10,w-59);p.piece(49,x+30,y+h-28,w-59);
        p.piece(47,x+10,y+28,20,h-56);p.piece(52,x+w-29,y+28,20,h-56);
        p.piece(44,x+10,y+10);p.piece(46,x+w-29,y+10);
        p.piece(48,x+10,y+h-28);p.piece(50,x+w-29,y+h-28);
        for(int i=0;i<2;i++){
            int a=i?y+h-11:y;
            p.piece(36,x,a);p.piece(37,x+11,a,w-22);p.piece(36,x+w-11,a,0,0,1);
        }
        p.piece(42,x,y+11,11,h-22);p.piece(42,x+w-11,y+11,11,h-22,1);
        if(title){
            const auto *caption=word(title);
            int span=length(caption)+50,left=320-span/2;
            p.piece(33,left,y-11);p.piece(34,left+16,y-11,span-32);
            p.piece(33,left+span-16,y-11,0,0,1);
            p.label(320,y-11+parts[34].h/2-3,caption,white);
        }
    }
    int row(int r)const{return y+29+17*r;}
    void mark(int id,int dx,int dy,int flip=0){
        const auto &a=parts[id];
        p.c.blit(a.id,dx,dy+top,a.x,a.y,a.w,a.h,0,0,flip,fade);
    }
    void choice(int cx,int index,const char *str,bool active){
        p.label(cx,row(index),str,active?lit:black,false);
        if(active){
            const int w=length(str);
            mark(89,cx-w/2-16,row(index)-6);
            mark(88,cx+(w+1)/2,row(index)-6);
        }
    }
    void button(char key,unsigned caption,int dx,int index){
        p.c.pad_button(x+dx,row(index)-6+top,key);
        text(p.c,x+dx+21,row(index)-10,word(caption),black,1);
    }
    void control(int index,const char *name,const char *value,float level,bool active){
        const int cy=row(index),left=x+260;
        if(active){
            mark(89,x+20,cy-5);
            mark(128,left-parts[128].w-3,cy-7);mark(128,left+143,cy-7,1);
        }
        text(p.c,x+40,cy-10,name,active?lit:black,1,x+40,left-14);
        if(value){
            const auto &a=parts[61];
            p.c.blit(a.id,left,cy-7+top,a.x,a.y,a.w,a.h,140,17,0,26);
            p.outline(left,cy-7,140,17);
            p.label(left+70,cy,value,black,false);
        }else{
            const int side=parts[165].w;
            p.piece(165,left,cy-4);p.piece(164,left+side,cy-4,140-2*side);
            p.piece(165,left+140-side,cy-4,0,0,1);
            p.piece(166,left+int(level*(140-parts[166].w)),cy-4);
        }
    }
};
}
void settings_draw(Canvas &c){
    namespace o=option_ui;
    if(l.which==o::playlist){
        const auto &dj=disc_music::player;
        o::Panel p(c,444,15);
        char buf[72];
        snprintf(buf,sizeof buf,"Disc music    %u / %u",dj.index+1,disc_music::count);
        p.choice(320,0,buf,false);
        const unsigned first=dj.index<3?0:dj.index+4>disc_music::count?disc_music::count-7:dj.index-3;
        for(unsigned i=0;i<7;i++)
            p.choice(320,i+2,disc_music::songs[first+i].name,first+i==dj.index);
        const char *repeat=dj.repeat==disc_music::All?"All":dj.repeat==disc_music::One?"One":"Off";
        snprintf(buf,sizeof buf,"Repeat   %s       Shuffle   %s",repeat,dj.shuffle?"On":"Off");
        p.choice(320,10,dj.failed?"Track unavailable":buf,false);
        c.prompt(p.row(12)-10+field_display::top,dj.active?"A  Stop     X  Repeat     Y  Shuffle":"A  Play     X  Repeat     Y  Shuffle",menu_display::black);
        c.prompt(p.row(14)-10+field_display::top,"Left / Right  Page      B  Back",menu_display::black);
        return;
    }
    if(l.which==o::menu){
        static constexpr unsigned pages[]={773,778,800,482};
        o::Panel p(c,300,9,788);
        for(unsigned i=0;i<4;i++)p.choice(320,i+1,word(pages[i]),i==l.cursor);
        p.button('A',212,40,6);p.button('B',753,152,6);
        c.prompt(p.row(8)-11+field_display::top,"Y  Xbox options",menu_display::black);return;
    }
    if(l.which==o::services){
        namespace co=character_options;
        const auto &r=service_map::edit;
        o::Panel p(c,456,13);
        p.control(1,"Map services",r.enabled?"On":"Off",0,l.cursor==0);
        for(unsigned i=0;i<7;i++){
            unsigned v=r.color[i];
            p.control(i+2,service_map::titles[i],co::colors[v],0,l.cursor==i+1);
            c.box(p.x+421,p.row(i+2)-4+field_display::top,10,10,v?co::swatches[v]:0xffd4c06f);
        }
        p.control(9,"Spell merchants",r.mine?"My class":"All",0,l.cursor==8);
        c.prompt(p.row(11)-10+field_display::top,"Start  Save     B  Colors",menu_display::black);
        return;
    }
    if(l.which==o::display||l.which==o::color){
        namespace co=character_options;
        o::Panel p(c,456,o::rows()+4);
        static const char *const fields[]={"First-person turn","Third-person turn","Shortcut counts","Color vision",
            "Text outline","Health percent","Name tags","Overhead names","NPC name","Player name","Pet name","Group name",
            "Hostile name","Chat palette","Map palette","Quest symbols"};
        const char *modes[]={"Original","Protanopia","Deuteranopia","Tritanopia"};
        const char *hp[]={"Off","Target","Group","All"};
        const char *tags[]={"Everyone","Party","Target","Hidden"};
        for(unsigned i=0;i<8;i++){
            const unsigned k=i+(l.which==o::display?0:8),v=co::edit.v[k];
            char rate[18];snprintf(rate,sizeof rate,"%u%%",v*25);
            auto value=k<2?rate:k==co::palette?modes[v]:k==co::meters?hp[v]:k==co::names?tags[v]:
                k>=co::npc&&k<=co::enemy?co::colors[v]:v?"On":"Off";
            p.control(i+1,fields[k],value,0,l.cursor==i);
            if(k>=co::npc&&k<=co::enemy&&v)c.box(p.x+421,p.row(i+1)-4+field_display::top,10,10,co::swatches[v]);
        }
        if(l.which==o::display)p.control(9,"Favor same floor",co::local_edit&co::same_floor?"On":"Off",0,l.cursor==8);
        c.prompt(p.row(o::rows()+2)-10+field_display::top,l.which==o::display?"Y  Colors     Start  Save     B  Back":"X  Map     Y  Display     Start  Save     B  Back",menu_display::black);
        return;
    }
    if(l.which==o::confirm){
        o::Panel p(c,300,5,1633);
        p.choice(320,1,word(1634),false);
        p.choice(270,3,word(21),l.cursor==0);p.choice(370,3,word(22),l.cursor==1);return;
    }
    if(l.which==o::saving){
        o::Panel p(c,400,3);
        p.choice(320,0,"Saving game options.",false);
        p.choice(320,1,"Do not switch off the Xbox.",false);return;
    }
    if(l.which==o::failed){
        o::Panel p(c,440,6);
        p.choice(320,1,word(1609),false);
        p.choice(320,3,"Check Xbox storage and try again.",false);
        p.choice(320,5,word(786),true);return;
    }
    static constexpr unsigned labels[]={738,739,759,1792,747,752,794,1604,0,751,772,782,801};
    static constexpr unsigned songs[]={517,795,796,797,798,799,1576,1577,1578,1630};
    static constexpr const char *tiers[]={"Off","High","Medium"};
    auto on=[](bool x){return x?551u:552u;};
    const unsigned value[]={on(!prefs.faction_disabled),on(!prefs.loot_disabled),on(!prefs.damage_disabled),
        on(prefs.auto_attack),prefs.third_person?68u:805u,prefs.pitch_axis?779u:784u,
        prefs.soft_keyboard?755u:802u,on(prefs.vibration),0,songs[prefs.battle_music%10],0,0,prefs.sound_output?804u:781u};
    const unsigned first=l.which==o::game?0:l.which==o::sound?9:3;
    const unsigned count=o::rows();
    o::Panel p(c,440,count+3);
    for(unsigned i=0;i<count;i++){
        const unsigned j=i+first;
        p.control(i+1,j==8?"Profanity Filter":word(labels[j]),
            j==8?tiers[o::edit]:value[j]?word(value[j]):nullptr,
            j==10?prefs.fx_volume:prefs.music_volume,i==l.cursor);
    }
    p.button('B',750,40,count+2);
    if(l.which==o::sound){
        c.pad_button(p.x+241,p.row(count+2)-6+field_display::top,'X');
        field_display::text(c,p.x+262,p.row(count+2)-10,"Disc music",menu_display::black,1);
    }
}
