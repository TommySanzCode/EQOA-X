// Desktop-only counter window snapshots. No socket, saves, or live character data.
#include <cassert>
#include <cstdio>
#include <cstring>
#include "session.h"
#include "interface.hpp"
#include "start_menu.hpp"
#include "quick_bars.hpp"
#include "gear_levels.hpp"
#include "loot_cursor.hpp"
#include "start_data.hpp"
#include "layers.inc"
using namespace ui;

static FILE *atlas;
extern "C" int media_fetch(const char *name,unsigned at,void *dest,unsigned bytes){
    assert(!strcmp(name,"data\\ui.pix"));
    assert(!fseek(atlas,at,SEEK_SET)&&fread(dest,1,bytes,atlas)==bytes);
    return 1;
}
static Link s{};
static Layer l{};
static struct {
    Layer parents[12],bank_other;
    unsigned tick,held,depth,operation,ref_index,item_ref,quantity,maximum,quantity_step,asking_price;
    quick_bars::State bars;
    loot_cursor::State loot;
    start_menu::Cursor menu_cursor;
    char menu_location_rows[2][64];
} g{};
constexpr unsigned none=~0u;
enum {A=1,B=2,X=4,Y=8,start=16,back=32,PAD_LT=64,PAD_RT=128,PAD_BLACK=256};
bool hit(unsigned){return false;}
int vertical(){return 0;}
int horizontal(){return 0;}
void select(unsigned){}
unsigned cycle(unsigned i,int,unsigned){return i;}
void pop(){assert(g.depth);l=g.parents[--g.depth];}
void push(Page p,unsigned w=0){assert(g.depth<12);g.parents[g.depth++]=l;l={p,0,w};}
void root(Page p){g.depth=0;l={p,0,0};}
void hint(const char*){}
void sound_ui(unsigned){}
int command(unsigned,unsigned,unsigned){assert(false);return 0;}
int request(unsigned,const void*,unsigned){assert(false);return 0;}
const Entity *find(unsigned){return nullptr;}
namespace squad {
    bool master(){return false;}
    void assign(const Gear&){}
    void ask(unsigned,unsigned,unsigned,const char*){}
}
namespace auction {void open(){}}
namespace reports {constexpr unsigned edition=0;}
namespace pack_actions {
    struct {unsigned pos,sort,order[MAX_GEAR];} grid{};
    bool valid(){return false;}
}
#include "font.inc"
#include "start_menu.inc"
#include "counter.inc"
#include "pack_display.inc"
#include "dialog.inc"
#include "service_display.inc"

static void capture(const char *file){
    constexpr int w=640,h=480,n=w*h;
    static unsigned buffer[n+2*w];
    Canvas canvas{buffer+w,w};
    for(unsigned &p:buffer)p=0xdeadbeef;
    for(int i=0;i<n;++i)canvas.pixels[i]=0xff253333;
    menu_display::lower(canvas);
    const Layer before=l;
    counter_draw(canvas);
    assert(before.page==l.page&&before.which==l.which&&before.cursor==l.cursor);
    for(int i=0;i<w;++i)assert(buffer[i]==0xdeadbeef&&buffer[n+w+i]==0xdeadbeef);
    unsigned drawn=0;
    for(int i=0;i<w*330;++i)drawn+=canvas.pixels[i]!=0xff253333;
    assert(drawn>1000);
    FILE *f=fopen(file,"wb");
    assert(f&&fwrite(canvas.pixels,4,n,f)==n);
    assert(!fclose(f));
}

int main(int argc,char **argv){
    assert(argc==2);atlas=fopen(argv[1],"rb");assert(atlas);
    const Gear items[]={
        {1,1612474497u,1,2,88,1,1280,1400,"Rusty Glaive","This old glaive was once a mighty pole arm. Its blade is now dull."},
        {2,47323628u,1,-1,73,1,800,800,"Rusty Sickle","A crudely crafted sickle now covered in rust."},
        {3,1872350256u,1,-1,148,1,1300,1300,"Rusty Longspear","A rusty longspear."},
        {4,1681985143u,1,-1,164,1,1400,1400,"Rusty Dirk","A crudely crafted dirk now covered in rust."},
        {5,2515982838u,1,-1,111,1,1200,1200,"Rusty Foil",""},
        {6,445518418u,1,-1,0,1,200,200,"Apprentice Sword","A very simple sword used only for training."}
    };
    s.item_count=8;s.stock_count=6;s.player.who.level=10;
    for(unsigned i=0;i<s.item_count;++i){s.items[i]=items[i%6];s.items[i].id=i+1;}
    for(unsigned i=0;i<s.stock_count;++i){s.stock[i]=items[5-i];s.stock[i].equip=-1;}
    s.items[7].count=42;s.items[7].limit=99;
    s.pack_quote=s.stock_quote=1;s.pack_flags[7]=ITEM_STACKABLE;
    s.coin=5051;s.deposit=999999999;
    s.store_kind=VAULT;push(Page::store,VAULT);capture("bank.bgra");
    s.market.ready=s.market.bank=1;l.cursor=2;capture("bank-auction.bgra");
    l.cursor=0;push(Page::bank_money);capture("bank-money.bgra");
    shop_order::begin(BANK_MONEY,s.coin,0);push(Page::quantity);capture("deposit.bgra");pop();
    shop_order::begin(BANK_MONEY,s.deposit,1);push(Page::quantity);
    g.quantity=123456789;g.quantity_step=10000;capture("withdraw.bgra");pop();pop();
    g.bank_other={Page::listing,3,WITHDRAW_ITEM};
    push(Page::listing,DEPOSIT_ITEM);l.cursor=7;l.first=2;capture("bank-items.bgra");
    shop_order::begin(DEPOSIT_ITEM,42,7);push(Page::quantity);capture("bank-stack.bgra");pop();
    g.bank_other=l;l={Page::listing,3,WITHDRAW_ITEM};capture("bank-right.bgra");
    s.stock_count=0;l.cursor=0;capture("bank-empty.bgra");s.stock_count=6;
    root(Page::play);s.store_kind=SHOP;push(Page::store,SHOP);
    strcpy(s.greeting,"Welcome, adventurer. What can I do for you today?");
    l.cursor=1;capture("merchant.bgra");push(Page::listing,SELL_ITEM);
    l.cursor=7;l.first=2;shop_order::begin(SELL_ITEM,42,7);push(Page::quantity);
    g.quantity=13;capture("sell-stack.bgra");pop();
    auto warning=[](unsigned i,unsigned flags,unsigned choice,const char *file){
        s.pack_flags[i]=flags;l.cursor=i;l.first=0;
        shop_order::begin(SELL_ITEM,1,i);push(Page::sale_confirm);l.cursor=choice;
        capture(file);pop();
    };
    warning(0,0,1,"sale-equipped.bgra");
    warning(1,ITEM_PREPARED,0,"sale-prepared.bgra");
    warning(2,ITEM_NO_TRADE,1,"sale-notrade.bgra");
    strcpy(s.items[3].name,"An unusually long item name to check warning line wrap");
    warning(3,0,1,"sale-ordinary.bgra");
    assert(!fclose(atlas));
}
