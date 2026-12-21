// VIWndList style 1, VIWndMerchant and VIWndItemMenu. The service supplies
// the stock, prices, item IDs, descriptions and wear. The standard database
// level is a display hint only. Never decide whether to submit an action here.
namespace pack_display {
using menu_display::Paint;
using menu_display::top;
using menu_display::black;
using menu_display::white;
using menu_display::text;

void paper(Paint &p,int x,int y,int w,int h){
    p.piece(35,x+20,y+18,w-40,h-37);
    p.piece(44,x,y);p.piece(45,x+20,y,w-40);p.piece(46,x+w-20,y);
    p.piece(47,x,y+18,20,h-37);p.piece(52,x+w-20,y+18,20,h-37);
    p.piece(48,x,y+h-19);p.piece(49,x+20,y+h-19,w-40);p.piece(50,x+w-20,y+h-19);
}

void item_tile(Paint &p,const Gear &item,int x,int y,bool equipped,bool tooHigh,bool topRight){
    const auto *icon=item.icon>251?sheet(item.icon,true):nullptr;
    // VIWndList::DrawIcon samples just the 114 by 44 top-left rectangle.
    if(icon&&icon->w>=114&&icon->h>=44)p.c.blit(item.icon,x,y+top,0,0,114,44);
    else{
        p.piece(1,x,y);
        if(item.icon&&(icon||item.icon<=251))p.c.icon(item.icon,x+41,y+6+top,32);
        else p.label(x+57,y+20,"?",white);
    }
    int base=equipped?137:tooHigh?139:0;
    if(base){
        for(int k=0;k<3;k++){
            const auto &t=parts[base+(k==1)];
            p.c.blit(t.id,x+(k==0?2:k==1?8:106),y+2+top,t.x,t.y,t.w,t.h,k==1?98:6,41,k==2,76);
        }
    }
    if(item.count>1){
        char n[16];snprintf(n,sizeof n,"%d",item.count);
        const int dx=topRight?x+114-menu_display::length(n):x+5;
        const int dy=topRight?y:y+21;
        text(p.c,dx+1,dy+1,n,black,1,x,x+114);
        text(p.c,dx,dy,n,white,1,x,x+114);
    }
}

void rail(Paint &p,int x,int y){
    static_assert(parts[36].w==11&&parts[36].h==11&&parts[82].w==13);
    p.piece(51,x+11,y+11,127,264);
    p.piece(36,x,y);p.piece(37,x+11,y,127);p.piece(36,x+138,y,0,0,1);
    p.piece(42,x,y+11,11,264);p.piece(42,x+138,y+11,11,264,1);
    p.piece(153,x,y+275);p.piece(37,x+11,y+275,127,0,2);p.piece(153,x+138,y+275,0,0,1);
    p.piece(38,x+67,y);p.piece(38,x+67,y+275,0,0,2);
    for(int i=1;i<4;i++){
        p.piece(43,x,y+64*i);
        p.piece(43,x+138,y+64*i,0,0,1);
    }
}
void rows(Paint &p,const Gear *items,unsigned total,int x,Layer &view,bool bank=false,bool active=true){
    if(view.cursor>=total)view.cursor=total?total-1:0;
    if(view.first>view.cursor)view.first=view.cursor;
    if(view.cursor>=view.first+6)view.first=view.cursor-5;
    unsigned last=total>6?total-6:0;
    if(view.first>last)view.first=last;
    for(unsigned row=0;row<6;row++){
        const int y=48+44*int(row);
        unsigned i=view.first+row;
        if(i>=total){p.piece(1,x,y);continue;}
        const Gear &item=items[i];
        item_tile(p,item,x,y,item.equip>=0,gear_levels::reference(item.name,item.desc,item.max_hp)>s.player.who.level,bank);
        if(active&&i==view.cursor)p.piece(86,bank?x-2:x+118,y+14,0,0,bank?1:0);
    }
    const int bar=x+(bank?115:143);
    p.piece(81,bar,46);p.piece(82,bar,58,13,245);p.piece(83,bar,303);
    p.piece(84,bar-1,46+(last?int(255*view.first/last):0));
}

void belt(Paint &p){
    static constexpr unsigned ids[]={5,5,3,2};
    p.piece(158,522,60);
    for(int i=0;i<4;i++){
        p.piece(121,522,65+i*32,34,i==3?28:32);
        p.piece(ids[i],528,68+i*32);
        if(g.bars.selected[2]==unsigned(i))p.piece(86,503,70+i*32,0,0,1);
    }
    p.piece(158,522,189,34,3,2);
    const auto *bound=g.bars.get(s.items,s.item_count);
    char label[32];snprintf(label,sizeof label,"Quick slot %u",g.bars.selected[2]+1);
    p.label(539,211,label,white);
    if(bound)p.c.wrap(462,222+top,159,bound->name,2,ivory);
    p.c.prompt(262+top,"Left / Right",white,539);
    const bool same=s.item_count && bound==s.items+l.cursor;
    p.c.prompt(285+top,s.retail_caps?"Black  Prepare":same?"Black  Clear":bound?"Black  Replace":"Black  Assign",gold,539);
}

// The wire item record does not include full PS2 stats. The expanded
// view keeps the full host description accessible on a single button hold.
void inspect(Paint &p,const Gear &item,unsigned level){
    p.c.box(95,32+top,450,281,0xff081214);
    p.outline(95,32,450,281);
    p.c.wrap(115,47+top,410,item.name,2,gold);
    char line[64];
    if(level){
        snprintf(line,sizeof line,"%s: %u     Your level: %u",word(503),level,unsigned(s.player.who.level));
        p.c.text(115,96+top,line,ivory,525);
    }
    if(item.equip>=0)snprintf(line,sizeof line,"Equipped     Condition %u / %u",item.hp,item.max_hp);
    else if(item.max_hp)snprintf(line,sizeof line,"Condition %u / %u",item.hp,item.max_hp);
    else snprintf(line,sizeof line,"Quantity %d",item.count>0?item.count:1);
    p.c.text(115,118+top,line,ivory,525);
    p.c.wrap(115,142+top,410,item.desc,7,white);
    p.c.prompt(282+top,"Release [Back] to return",gold);
}
void draw_grid(Canvas &c){
    auto &grid=pack_actions::grid;
    if(!pack_actions::valid()||grid.pos>=s.item_count)return;
    Paint p{c};c.window(48,43,544,378);c.title(150,31,340,word(416));
    unsigned first=grid.pos/16*16;
    for(unsigned i=first;i<s.item_count&&i<first+16;i++){
        const auto &it=s.items[grid.order[i]];
        int x=75+126*int(i%4),y=66+54*int((i-first)/4);
        if(grid.pos==i)c.box(x-3,y+top-3,120,50,gold);
        item_tile(p,it,x,y,it.equip>=0,false,true);
    }
    const char *labels[]={"Pack order","Name","Quantity","Equipped first"};
    char caption[84];snprintf(caption,sizeof caption,"%s   %u / %u",labels[grid.sort],grid.pos+1,s.item_count);
    c.center(304,s.items[l.cursor].name,gold);c.center(330,caption,sand);
    c.prompt(367,"A  Compare    X  Sort    LT / RT  Page    B  List");
}
void draw(Canvas &c,bool bag,bool buying,Layer &view=l){
    Paint p{c};
    auto *items=buying?s.stock:s.items;
    const unsigned n=buying?s.stock_count:s.item_count;
    p.piece(32,-1,-1,642,332);
    p.piece(51,-1,48,bag?176:156,265);
    rows(p,items,n,bag?32:12,view);
    const int x=bag?187:167;
    if(bag){
        paper(p,x,48,256,265);
        p.piece(51,454,48,186,265);
        p.piece(42,443,48,11,265,1);
        belt(p);
    }else{
        paper(p,167,48,289,202);
        paper(p,456,48,184,202);
        paper(p,167,250,473,65);
        char msg[64];
        if(n){
            c.text(476,66+top,"Price",black);
            snprintf(msg,sizeof msg,"%u %s",items[view.cursor].price,word(479));
            c.text(476,88+top,msg,black,624);
        }
        c.text(476,120+top,"On hand",black);
        snprintf(msg,sizeof msg,"%u %s",s.coin,word(479));c.text(476,142+top,msg,black,624);
        c.prompt(181+top,buying?"A  Buy":"A  Sell",black,547);
        c.prompt(204+top,"B  Back",black,547);
    }
    p.piece(37,0,37,640);p.piece(40,0,313,640);
    for(int i=1;i<=5;i++){
        p.piece(38,i*640/6-parts[38].w/2,37);
        p.piece(41,i*640/6-parts[41].w/2,313);
    }
    p.heading(bag?word(416):buying?"Buy":"Sell");
    if(!n){p.label(x+125,135,"Empty",black,false);return;}
    c.prompt(10+top,bag&&(s.extras&reports::edition)?"R3  Grid    Hold [Back]  Inspect":"Hold [Back]  Inspect",white,bag?451:535);
    const Gear &item=items[view.cursor];
    const int tx=x+17,w=bag?222:256;
    const unsigned level=gear_levels::reference(item.name,item.desc,item.max_hp);
    char m[80];
    c.wrap(tx,62+top,w,item.name,2,menu_display::lit);
    int y=108;
    auto line=[&](const char *t){c.text(tx,y+top,t,black,tx+w);y+=20;};
    if(level){
        snprintf(m,sizeof m,"%s: %u",word(503),level);line(m);
        if(s.player.who.level<level){
            snprintf(m,sizeof m,"Your level: %u",unsigned(s.player.who.level));line(m);
        }
    }
    if(item.count>1){snprintf(m,sizeof m,"Quantity: %d",item.count);line(m);}
    if(item.max_hp){
        snprintf(m,sizeof m,"Condition: %u/%u",item.hp,item.max_hp);line(m);
    }
    if(item.equip>=0&&!buying)line("Equipped");
    if(bag){
        c.wrap(tx,y+top+4,w,item.desc,(256-y)/20,black);
        c.prompt(259+top,s.retail_caps?"Y  Menu    X  Use":item.equip>=0?"Y  Unequip    X  Use":"A  Equip    X  Use",black,315);
        c.prompt(282+top,"White  Worn    B  Exit",black,315);
    }else c.wrap(184,259+top,437,item.desc,2,black);
    if(&view==&l&&(g.held&back)&&(!bag||!l.which))inspect(p,item,level);
}
}
