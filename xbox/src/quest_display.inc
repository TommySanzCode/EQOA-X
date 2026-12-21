// VIWndQuestLog (004D1940), VIUIWindow style 0. The linked disc uses
// Remove here. The later game in the reference footage says Select.
// Preserve the Xbox map shortcut and leave removal behind a confirmation.
namespace quest_display {
using menu_display::Paint;
using menu_display::text;
using menu_display::length;
using menu_display::top;
constexpr unsigned black=menu_display::black,white=menu_display::white;

void frame(Paint &p){
    p.piece(32,-1,-1,641,332);
    p.piece(35,75,65,491,229);
    p.piece(44,55,47);p.piece(45,75,47,491);p.piece(46,566,47);
    p.piece(47,55,65,20,229);p.piece(52,566,65,20,229);
    p.piece(48,55,294);p.piece(49,75,294,491);p.piece(50,566,294);
    for(int y=37;y<=312;y+=275){
        p.piece(36,45,y);p.piece(37,56,y,528);p.piece(36,584,y,0,0,1);
    }
    p.piece(42,45,48,11,264);p.piece(42,584,48,11,264,1);
    const auto *title=word(573);
    const int w=length(title)+50,x=320-(w>>1);
    p.piece(33,x,26);p.piece(34,x+16,26,w-32);p.piece(33,x+w-16,26,0,0,1);
    p.label(320,26+parts[34].h/2-3,title,white);
    const auto &shade=parts[61];
    p.c.blit(shade.id,71,59+top,shade.x,shade.y,shade.w,shade.h,498,208,0,26);
    p.outline(71,59,498,208);
    p.piece(81,565,59);p.piece(82,565,71,13,183);p.piece(83,565,254);
    p.c.pad_button(85,282+top,'A');text(p.c,103,277,word(516),black,1,103,177);
    p.c.pad_button(178,282+top,'B');text(p.c,196,277,word(161),black,1);
}

// Return a byte boundary, never a partial glyph. The Xbox wire field is
// bounded to 255 bytes plus a terminator. Reflow only at a real line break.
const char *next(const char *p,char *out){
    int width=0;
    const char *q=p,*split=nullptr;
    while(*q&&*q!='\n'){
        width+=glyphs[(unsigned char)*q].w+1;
        if(width>462&&q!=p){if(split&&split>p)q=split;break;}
        if(*q==' ')split=q;
        ++q;
    }
    if(out){memcpy(out,p,q-p);out[q-p]=0;}
    if(*q=='\n')++q;
    while(*q==' ')++q;
    return q;
}

struct Lines {
    unsigned start[9]{},first=0,limit=0;
    void layout(unsigned selected,unsigned &origin){
        const unsigned n=s.quest_count;
        for(unsigned i=0;i<n;i++){
            const char *p=s.quests[i];
            start[i+1]=start[i];
            do{p=next(p,nullptr);++start[i+1];}while(*p);
        }
        if(!n||selected>=n){origin=0;return;}
        limit=start[n]>12?start[n]-12:0;
        first=origin<limit?origin:limit;
        if(start[selected+1]>first+12)first=start[selected+1]-12;
        if(start[selected]<first)first=start[selected];
        origin=first;
    }
    int thumb()const{return 59+(limit?193*first/limit:0);}
};

void question(Paint &p){
    // VIWndMBox type 1, default No. The host is authoritative on removal.
    p.c.box(100,115+top,407,83,0xff251f18);
    p.outline(100,115,407,83);
    p.label(303,137,word(574),white,true,110,496);
    for(unsigned i=0;i<2;i++){
        const auto *name=word(21+i);
        int cx=i?403:201;
        p.label(cx,171,name,i==l.cursor?menu_display::yellow:white);
        if(i==l.cursor){
            p.piece(89,cx-20-length(name)/2,166);
            p.piece(88,cx+8+length(name)/2,166);
        }
    }
}

void draw(Canvas &c,bool confirm){
    auto &page=confirm&&g.depth?g.parents[g.depth-1]:l;
    if(page.cursor>=s.quest_count){page.cursor=s.quest_count?s.quest_count-1:0;page.first=0;}
    Lines lines{};lines.layout(page.cursor,page.first);
    Paint p{c};
    frame(p);
    if(!confirm)c.prompt(9+top,"White  City guide",white,524);
    p.piece(84,564,lines.thumb());
    for(unsigned i=0;i<s.quest_count;i++){
        if(lines.start[i+1]<=lines.first)continue;
        if(lines.start[i]>=lines.first+12)break;
        const bool active=i==page.cursor;
        const char *q=s.quests[i];
        for(unsigned j=lines.start[i];j<lines.start[i+1]&&j<lines.first+12;j++){
            char line[256];
            q=next(q,line);
            if(j<lines.first)continue;
            int y=56+int(j-lines.first)*17;
            if(active&&j==lines.start[i]){
                const auto &a=parts[89];
                c.blit(a.id,74,y+5+top,a.x,a.y,a.w,a.h,0,0,0,field_display::opacity(g.menu_cursor.alpha));
            }
            text(c,90,y,line,active?menu_display::lit:black,1,90,560);
        }
    }
    g.menu_cursor.animate(g.tick);
    if(confirm)question(p);
}
}
