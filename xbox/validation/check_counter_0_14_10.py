"""0.14.10 packet to UI replays. No live accounts, servers or transactions."""
from counter_replay import run

run(r'''
unsigned char traits[16],stock_traits[16];
void snapshot(unsigned kind,unsigned stamp,const Gear *rows,const unsigned char *flags,unsigned count){
    unsigned char wire[4+241*16]={};
    memcpy(wire,&stamp,4);
    memcpy(wire+4,rows,count*sizeof(Gear));
    memcpy(wire+4+count*sizeof(Gear),flags,count);
    assert(decode(kind,wire,4+241*count));
}
void order(unsigned kind,unsigned key,unsigned n,unsigned serial,unsigned owner,unsigned yes=0){
    assert(outgoing==24&&number(tx)==(kind<<16|24));
    assert(number(tx,4)==key&&number(tx,8)==n&&number(tx,12)==serial);
    assert(number(tx,16)==owner&&number(tx,20)==yes);
    outgoing=0;
}
void update(unsigned seq,unsigned count,unsigned money,bool joined=true){
    FieldSelection focus,other(focus.other_bank());g.pressed=A;
    unsigned cash[]={money,1800};
    assert(decode(BALANCE,cash,8));
    snapshot(SHOP_QUOTE,seq+20,stock,stock_traits,16);
    snapshot(PACK_QUOTE,seq,pack,traits,count);
    if(joined)header(SHOP,22,"Welcome");
    focus.sync();other.sync();dispatch();press(g.pressed);
    if(!joined){header(SHOP,22,"Welcome");dispatch();press();}
}
int main(){
    static_assert(COUNTER_QUERY==59);
    s.connected=s.trusted=s.host.version=s.signed_in=1;g.inside=true;
    unsigned char bad[245]={};
    assert(!decode(PACK_QUOTE,bad,245));bad[0]=1;bad[244]=16;
    assert(!decode(PACK_QUOTE,bad,245)&&!decode(SHOP_QUOTE,bad,244));
    assert(!decode(VAULT_QUOTE,bad,3)&&!decode(SHOP_QUOTE,bad,4+241*257));
    for(unsigned i=0;i<16;i++){
        Gear &it=pack[i];it.id=100+i;it.count=it.limit=1;it.equip=-1;it.price=2;
        stock[i]=it;stock[i].id=200+i;traits[i]=ITEM_MISC;
    }
    // Same scrolled selection and Tunar changes as the 14n capture.
    pack[8].price=48;pack[10].price=20;
    update(1,11,4981);assert(l.page==Page::store&&opens==1);
    press(PAD_UP);assert(!l.cursor);
    press(PAD_DOWN);press(A);press(PAD_RT);press(PAD_DOWN);press(PAD_DOWN);l.first=3;
    press(A);order(SELL_ITEM,108,1,1,22);press(A);assert(!outgoing);
    pack[8]=pack[9];pack[9]=pack[10];update(2,10,5029,false);
    assert(l.page==Page::listing&&l.cursor==8&&l.first==3&&s.coin==5029&&opens==1);
    press(A);order(SELL_ITEM,109,1,2,22);pack[8]=pack[9];update(3,9,5031);
    press(A);order(SELL_ITEM,110,1,3,22);update(4,8,5051);
    assert(l.page==Page::listing&&l.cursor==7&&l.which==SELL_ITEM&&opens==1);
    // A second press cannot sell a protected item. Left and A are required.
    for(unsigned warn:{930u,931u,932u,1842u}){
        pack[7].equip=warn==930?3:-1;
        traits[7]=warn==930?14:warn==931?14:warn==932?12:0;
        update(5,8,5051);press(A);
        assert(l.page==Page::sale_confirm&&l.cursor==1&&shop_order::warning()==warn);
        press(A);assert(!outgoing&&l.page==Page::listing);
        press(A);press(PAD_LEFT);press(B);assert(!outgoing&&l.page==Page::listing);
    }
    pack[7].count=34;traits[7]=ITEM_NO_TRADE|ITEM_STACKABLE|ITEM_MISC;
    update(6,8,5051);press(A);assert(l.page==Page::quantity&&g.quantity==1);
    press(PAD_LEFT);press(PAD_UP);press(PAD_RIGHT);press(PAD_DOWN);assert(g.quantity==10);
    press(A);assert(l.page==Page::sale_confirm&&l.cursor==1&&shop_order::warning()==932);
    press(PAD_LEFT);press(A);order(SELL_ITEM,107,10,6,22,1);
    update(7,8,5051);
    press(A);press(PAD_DOWN);press(A);assert(!outgoing&&l.page==Page::listing);
    press(A);press(A);press(PAD_LEFT);update(8,8,5051);
    press(A);assert(!outgoing&&l.page==Page::listing); // Same bytes, different snapshot.
    traits[7]=ITEM_MISC|ITEM_STACKABLE;update(9,8,5051);
    press(A);press(PAD_RT);press(A);order(SELL_ITEM,107,34,9,22);
    update(10,7,5119);assert(l.cursor==6);
    // Old listener loses the flags. Even a previously marked misc item must ask.
    assert(decode(INVENTORY,pack,sizeof pack)&&!s.pack_quote);
    press(A);assert(l.page==Page::sale_confirm&&l.cursor==1);
    press(PAD_LEFT);press(A);assert(outgoing==12&&number(tx,4)==106);outgoing=0;
    unsigned refused[]={10,0};assert(decode(SOUND_CUE,refused,8));press(A);
    press(B);assert(l.page==Page::store&&!l.cursor);
    press(A);press(A);order(BUY_ITEM,0,1,30,22);
    stock[0].limit=42;stock_traits[0]=1;update(11,8,5117);
    press(A);assert(l.page==Page::quantity);
    press(PAD_LEFT);press(PAD_DOWN);assert(g.quantity==42);
    stock[0].price=99;update(12,8,5117);press(A);assert(!outgoing&&l.page==Page::listing);
    press(A);press(PAD_RT);press(A);order(BUY_ITEM,0,42,32,22);
    press(start);assert(number(tx)==(CLOSE_COUNTER<<16|12));outgoing=0;
    update(13,9,959);assert(l.page==Page::play&&opens==1);
    command(INTERACT,22,0);outgoing=0;update(14,9,959);assert(opens==2);
    header(SHOP,23);dispatch();assert(opens==3&&s.store_id==23);
    // Bank money: selection clamping, wrap within a digit, stale balance and stamp.
    snapshot(VAULT_QUOTE,55,stock,stock_traits,9);header(VAULT,88);dispatch();
    s.market.bank=77;s.extras=1u<<28;
    press(A);assert(l.page==Page::bank_money);
    press(A);assert(l.page==Page::quantity&&!g.quantity&&g.quantity_step==1);
    press(A);assert(l.page==Page::bank_money&&!outgoing);
    press(A);press(PAD_DOWN);assert(g.quantity==9);press(PAD_UP);assert(!g.quantity);
    press(PAD_LEFT);press(PAD_UP);press(A);order(BANK_MONEY,0,10,77,959,1800);
    assert(l.page==Page::bank_money&&!l.cursor);
    unsigned cash[]={949,1810};assert(decode(BALANCE,cash,8));press();
    press(PAD_DOWN);press(A);press(PAD_LEFT);press(PAD_LEFT);press(PAD_LEFT);press(PAD_DOWN);
    assert(g.quantity==1810);s.market.bank++;press(A);assert(!outgoing&&l.page==Page::bank_money);
    press(PAD_DOWN);press(A);press(PAD_RT);s.deposit--;press(A);assert(!outgoing);
    press(PAD_DOWN);press(A);press(PAD_UP);press(A);order(BANK_MONEY,1,1,78,949,1809);
    s.deposit--;s.balance_seq++;press();press(B);
    assert(l.page==Page::store&&!l.cursor);
    // Dual lists have independent selection, scrolling and order sources.
    press(PAD_DOWN);press(A);assert(l.which==DEPOSIT_ITEM&&l.cursor==0);
    press(PAD_RT);press(PAD_RIGHT);press(PAD_DOWN);press(PAD_LEFT);assert(l.cursor==6);
    press(A);order(DEPOSIT_ITEM,106,1,14,88);
    snapshot(PACK_QUOTE,54,pack,traits,9);snapshot(VAULT_QUOTE,56,stock,stock_traits,10);press(A);assert(!outgoing);
    press(PAD_RIGHT);assert(l.cursor==1&&l.which==WITHDRAW_ITEM);
    press(A);order(WITHDRAW_ITEM,201,1,56,88);
    snapshot(VAULT_QUOTE,57,stock,stock_traits,9);press();
    press(PAD_LEFT);press(PAD_DOWN);press(A);assert(l.page==Page::quantity);
    press(PAD_RT);press(A);order(DEPOSIT_ITEM,107,34,54,88);
    snapshot(PACK_QUOTE,58,pack,traits,7);s.balance_seq++;press();
    assert(!shop_order::ticket.op);press(B);assert(l.page==Page::store&&l.cursor==0);
    s.market.ready=1;press(PAD_DOWN);press(PAD_DOWN);press(A);assert(l.page==Page::auction);
    pop();assert(l.page==Page::store&&l.cursor==0);
    puts("PASS 0.14.10 guarded sales, refresh, direct buys, 14j fallback, decimal editing, dual bank lists, order tags and auction entry.");
}
''')
