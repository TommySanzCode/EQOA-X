// VIWndSpellBook (CLIENT 00C93970). Coordinates use the original 448-line field.
namespace book_display {
using menu_display::Paint;
using menu_display::black;
using menu_display::white;
using menu_display::yellow;
using field_display::length;
using field_display::text;
constexpr int top=field_display::top;
static_assert(parts[77].w+parts[80].w+parts[78].w==114 && parts[80].h==44);

void parchment(Paint &p,int y,int height){
    const int bottom=y+height-19;
    p.piece(35,170,y+18,260,height-37);
    p.piece(45,170,y,260);p.piece(49,170,bottom,260);
    p.piece(47,150,y+18,20,height-37);p.piece(52,430,y+18,20,height-37);
    p.piece(44,150,y);p.piece(46,430,y);
    p.piece(48,150,bottom);p.piece(50,430,bottom);
}
void frame(Paint &p){
    p.piece(32,-1,0,642,331);
    parchment(p,50,177);parchment(p,227,88);
    p.piece(51,-1,50,140,265);p.piece(51,461,50,189,265);
    // The lower rail ends at the first line of the fixed chat area.
    auto rail=[&](int x,int w,int studs){
        p.piece(37,x,39,w);p.piece(40,x,315,w,16);
        for(int i=1;i<=studs;i++){
            const int at=x+i*(w/(studs+1)-parts[38].w/2);
            p.piece(38,at,39);p.piece(41,at,315,parts[41].w,16);
        }
    };
    rail(-1,140,1);rail(461,190,1);rail(139,322,2);
    p.piece(42,450,50,11,265,1);p.piece(36,450,39,0,0,1);
    p.piece(39,450,315,11,16,1);
    for(int i=1;i<=3;i++)p.piece(43,450,39+i*(294/4-parts[43].h/2),0,0,1);
    p.piece(81,137,47);p.piece(82,137,59,13,245);p.piece(83,137,304);
    p.piece(84,136,47+(s.spell_count>6?int(255*l.first/(s.spell_count-6)):0));
}
void tabs(Paint &p,int level){
    // Xbox has one continuous list. Keep the current level band foremost.
    const int band=level>0&&level<=60?(level-1)/10:0;
    p.piece(62,0,5);
    const auto &shade=parts[61];
    for(int i=0;i<6;i++){
        int x=37+i*73;
        p.piece(63,x,5);
        if(i)p.c.blit(shade.id,x,5+top,shade.x,shade.y,shade.w,shade.h,73,34,0,i*18);
    }
    p.piece(64,37+6*73-12,5);
    for(int i=0;i<6;i++)p.label(45+i*72,26,word(1729+(band+i)%6),white);
}
bool icon(Canvas &c,const Skill *a,int x,int y,int size){
    if(!a||!a->icon)return false;
    const auto *image=sheet(a->icon);
    if(!image||image->w<22||image->h<22)return false;
    c.blit(a->icon,x,y+top,0,0,22,22,size,size);
    return true;
}
void rows(Paint &p){
    // VIUI::BlitAbilityIcon and VIWndSpellBook::DrawIcon (00C95370).
    // The wire format carries the front image only.
    for(unsigned n=0;n<6;n++){
        const int y=50+44*int(n);
        const unsigned index=l.first+n;
        const Skill *a=index<s.spell_count?&s.spells[index]:nullptr;
        p.piece(77,4,y);p.piece(a?80:79,50,y);p.piece(78,102,y);
        if(!a)continue;
        if(!icon(p.c,a,66,y+12,22))
            text(p.c,12,y+11,a->name,black,1,12,110);
        if(index==l.cursor)p.piece(86,115,y+14);
    }
}
void description(Paint &p,const char *src){
    // Wrap by measured advance, preserving explicit breaks and splitting
    // words longer than the parchment width. Never borrow lines from chat.
    for(int i=0;i<4&&*src;i++){
        while(*src==' ')src++;
        const char *end=src,*space=nullptr;
        int width=0;
        while(*end&&*end!='\n'&&*end!='\r'){
            width+=glyphs[(unsigned char)*end].w+1;
            if(width>270)break;
            if(*end==' ')space=end;
            ++end;
        }
        if(width>270&&space)end=space;
        if(width>270&&end==src)++end;
        char line[sizeof s.spells[0].desc+4];
        int n=int(end-src);
        memcpy(line,src,n);line[n]=0;
        src=end;
        if(*src=='\r')src++;
        if(*src=='\n')src++;
        if(i==3&&*src){
            while(n&&length(line)+length("...")>270)line[--n]=0;
            memcpy(line+n,"...",4);
        }
        p.label(300,245+i*17,line,black,false,165,435);
    }
}
void details(Paint &p,const Skill *a,const Skill *destination){
    if(!a){p.label(300,135,word(641),black,false);return;}
    const bool memorized=a->slot>=0&&a->slot<10;
    char line[112];
    static field_display::Scroll title{},assigned{};
    auto name=[&](field_display::Scroll &scroll,unsigned id,int y,const char *value){
        const int x=166+scroll.update(id,length(value),268,true);
        text(p.c,x,y-10,value,black,1,166,434);
    };
    name(title,a->id,81,a->name);
    snprintf(line,sizeof line,"%s: %d    %s: %d",word(503),a->level,word(466),a->cost);
    p.label(300,105,line,black,false,165,435);
    if(a->range>=0.f&&a->range<1000000.f){
        const int tenths=int(a->range*10.f+.5f);
        snprintf(line,sizeof line,"%s: %d.%d",word(457),tenths/10,tenths%10);
        p.label(300,125,line,black,false,165,435);
    }
    if(memorized){
        snprintf(line,sizeof line,"Memorized    %s %d",word(295),a->slot+1);
        p.label(300,146,line,black,false,165,435);
    }
    snprintf(line,sizeof line,"%s %u: %s",word(295),g.spell+1,destination?destination->name:word(641));
    name(assigned,destination?destination->id:0,171,line);
    const int cast=memorized?length(word(463))+38:0;
    int x=300-(cast+length(word(1016))+22)/2;
    if(memorized){
        p.c.pad_button(x,186+top,'A');text(p.c,x+22,184,word(463),black,1);
        x+=cast;
    }
    p.c.pad_button(x,186+top,'X');text(p.c,x+22,184,word(1016),black,1);
    description(p,a->desc);
}
void slots(Paint &p,const Skill *const *bars){
    // DrawSlots10 (00C96888) uses ten named rows. Distinguish the two
    // quick bars and keep empty destinations in their actual positions.
    p.c.prompt(12+top,"LT RT  Level",white,82);
    p.c.prompt(12+top,"Left / Right  Slot",white,551);
    p.c.box(463,53+top,174,202,0xff010b0a);
    p.outline(463,53,174,202);
    p.piece(102,465,153,170);
    for(unsigned i=0;i<10;i++){
        const int y=57+19*int(i)+int(i/5)*4;
        const bool selected=i==g.spell;
        if(selected){
            p.c.box(465,y+top,170,19,0xff194050);
            p.piece(89,466,y+2);
        }
        char num[4];snprintf(num,sizeof num,"%u",i+1);
        const unsigned ink=selected?yellow:white;
        p.label(491,y+9,num,ink,false);
        const auto *a=bars[i];
        if(!a)continue;
        // Preserve the full name when the icon would crowd out its last letters.
        static field_display::Scroll labels[10]{};
        const int w=length(a->name);
        const int x=w<=110&&icon(p.c,a,503,y+1,17)?523:503;
        const int shift=w>633-x?labels[i].update(a->id,w,633-x,selected):0;
        text(p.c,x+shift,y-1,a->name,ink,1,x,633);
    }
    const auto cls=s.player.who.profession;
    if(unsigned(cls)<15){
        const unsigned id=menu_display::class_icon[cls];
        p.piece(130,509,262);p.piece(id,566-parts[id].w/2,262+(cls==14));
    }
    p.c.pad_button(475,262+top,'B');p.label(484,294,word(161),white);
}
void draw(Canvas &c){
    Paint p{c};
    const unsigned count=s.spell_count;
    if(l.cursor>=count)l.cursor=0;
    const Skill *current=l.cursor<count?&s.spells[l.cursor]:nullptr;
    if(!current)l.first=0;
    else if(l.cursor<l.first)l.first=l.cursor;
    else if(l.cursor-l.first>=6)l.first=l.cursor-5;
    if(count<6)l.first=0;
    else if(l.first>count-6)l.first=count-6;
    const Skill *bars[10]={};
    for(unsigned i=0;i<count;i++){
        const auto &a=s.spells[i];
        if(a.slot>=0&&a.slot<10)bars[a.slot]=&a;
    }
    frame(p);tabs(p,current?current->level:1);rows(p);slots(p,bars);
    details(p,current,g.spell<10?bars[g.spell]:nullptr);
    if(current)c.prompt(334+top,"Hold [Back]  Inspect",white);
}
}
