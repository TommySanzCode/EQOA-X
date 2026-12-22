// Native reconstruction from VIWndLoot::Init, OnDrawSelf and UpdateDesc
// (linked CLIENT 004B7510, 004B7628, 004B7CA8). Both lists use style 0.
// Never derive a take request from these pixels. See loot_cursor.hpp.
namespace loot_display {
using menu_display::Paint;
using menu_display::white;
using menu_display::top;
using dialog_display::Paragraph;

void list(Paint &p,bool corpse){
    const int x=corpse?144:5;
    pack_display::rail(p,x,10);
    const unsigned total=corpse?(s.stock_count?s.stock_count+2:1):s.item_count;
    const unsigned first=corpse?l.first:0;
    const int left=x+11;
    for(unsigned row=0;row<6;++row){
        int y=21+44*int(row);
        unsigned i=first+row;
        if(i>=total)p.piece(1,left,y);
        else if(corpse&&(i==0||i==total-1)){
            p.piece(1,left,y);
            if(!s.stock_count)p.label(left+57,y+22,word(641),white);
            else{
                p.label(left+57,y+11,word(i?600:601),white);
                p.label(left+57,y+30,word(301),white);
            }
        }else{
            const Gear &it=corpse?s.stock[i-1]:s.items[i];
            pack_display::item_tile(p,it,left,y,!corpse&&it.equip>=0,false,true);
        }
        if(corpse&&i==l.cursor)p.piece(86,left-2,y+22-parts[86].h/2,0,0,1);
    }
    const int bar=x+126;
    p.piece(81,bar,19);p.piece(82,bar,31,13,244);p.piece(83,bar,275);
    p.piece(84,bar-1,19+(total>6?int(first*253/(total-6)):0));
}
void describe(Canvas &c,const Gear &it){
    // VIInfoText::DescribeLootItem. Only use fields the service supplies
    // and an optional catalog level. Class/race restrictions aren't on the wire.
    char summary[144];
    int used=snprintf(summary,sizeof summary,"%s",it.name);
    if(it.count>1)used+=snprintf(summary+used,sizeof summary-used,"  (%d)",it.count);
    unsigned level=gear_levels::reference(it.name,it.desc,it.max_hp);
    if(level)snprintf(summary+used,sizeof summary-used,"\n%s: %u",word(503),level);
    Paragraph title{summary,300,false},details{it.desc,300,false};
    int n=title.lines(),m=*it.desc?details.lines():0;
    if(n>5)n=5;
    if(m>13-n)m=13-n;
    int h=(n+m+(m?1:0))*17+36,y=152-h/2;
    dialog_display::frame(c,300,y+10,320,h-20,1.f);
    title.paint(c,310,y+13,white,0,n);
    if(m)details.paint(c,310,y+13+(n+1)*17,white,0,m);
}
void draw(Canvas &c,bool master){
    Paint p{c};
    unsigned n=s.stock_count;
    loot_cursor::State::fit(l.cursor,l.first,n);
    list(p,false);list(p,true);
    bool item=l.cursor&&l.cursor<=n;
    if(item)describe(c,s.stock[l.cursor-1]);
    // Xbox shortcuts and group controls sit outside the two original lists.
    dialog_display::frame(c,20,298,600,31,1.f);
    c.prompt(304+top,!n?"B  Leave":master?
        (item?"A  Take   Y  Assign   Black  Abandon   B  Leave":"A  Select    Black  Abandon    B  Leave"):
        (item?"A  Take    X  Take All    [Back]  Inspect    B  Leave":"A  Select        X  Take All        B  Leave"),ivory);
}
}
